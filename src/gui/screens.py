# the gui pages, one per task
#
# every analysis page has the same layout (BasePage): title, short description, a card with
# the inputs and the main button, and a card with the results. the slow part of each task is
# run with app.run_in_background so the window does not freeze

import os
import tkinter as tk
from tkinter import filedialog

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter

from src.analytics.improvements import most_improved_players
from src.analytics.openings import filter_games, opening_popularity, plot_opening_popularity
from src.analytics.similarity import METRICS, favourite_black_openings, most_similar_players, time_format_percentages
from src.gui import theme
from src.gui.theme import CREAM, FONTS, INK, PAPER
from src.gui.widgets import (Badge, BrutalButton, ChoiceGroup, PlayerPicker, ResultsTable, ShadowBox,
                             bordered_entry, make_label)
from src.preprocessing.processor import preprocess, stats_summary
from src.utils.validators import TIME_CONTROLS, check_rating_range


def plural(count, word):
    return f"{count:,} {word}" if count == 1 else f"{count:,} {word}s"


def only_digits(text):
    # used to stop anything but whole numbers being typed in the rating boxes
    return text == "" or (text.isdigit() and len(text) <= 4)


def date_range_text(first, last):
    # "1 Aug 2026", "1 – 19 Aug 2026", or "28 Jul – 3 Aug 2026" if the months are different
    if first.date() == last.date():
        return f"{last.day} {last:%b %Y}"
    if (first.year, first.month) == (last.year, last.month):
        return f"{first.day} – {last.day} {last:%b %Y}"
    return f"{first.day} {first:%b} – {last.day} {last:%b %Y}"


class BasePage(tk.Frame):
    title = ""
    description = ""
    button_text = "Run"
    button_color = theme.PINK
    empty_text = "Results will appear here."
    needs_data = True  # False for pages that work without a loaded dataset

    def __init__(self, parent, app):
        super().__init__(parent, bg=CREAM)
        self.app = app
        page = tk.Frame(self, bg=CREAM)
        page.pack(fill="both", expand=True, padx=30, pady=(12, 10))

        make_label(page, self.title.upper(), "title").pack(anchor="w")
        description = make_label(page, self.description, "muted", wraplength=1150)
        description.pack(fill="x")
        # re-wrap when the window is resized so the text never makes the page wider
        description.bind("<Configure>", lambda event: description.configure(wraplength=max(event.width - 10, 200)))

        # inputs on the left, main button on the right with its message above it
        inputs_card = ShadowBox(page)
        inputs_card.pack(fill="x", pady=(10, 0))
        row = tk.Frame(inputs_card.inner, bg=PAPER)
        row.pack(fill="x", padx=20, pady=14)
        actions = tk.Frame(row, bg=PAPER)
        actions.pack(side="right", fill="y", padx=(24, 0))
        self.run_button = BrutalButton(actions, self.button_text.upper(), self.run, color=self.button_color)
        self.run_button.pack(side="bottom", anchor="e")
        self.badge = Badge(actions)
        self.badge.pack(side="bottom", anchor="e")
        inputs = tk.Frame(row, bg=PAPER)
        inputs.pack(side="left", fill="x", expand=True)
        self.build_inputs(inputs)

        results_card = ShadowBox(page)
        results_card.pack(fill="both", expand=True, pady=(14, 2))
        self.results = tk.Frame(results_card.inner, bg=PAPER)
        self.results.pack(fill="both", expand=True, padx=14, pady=10)
        self.placeholder = make_label(self.results, self.empty_text, "muted")
        self.build_results(self.results)
        self.show_placeholder()
        self.update_run_button()

    # each page fills these in
    def build_inputs(self, parent):
        pass

    def build_results(self, parent):
        pass

    def run(self):
        pass

    def show_message(self, text, kind="info"):
        self.badge.show(text, kind)

    def show_placeholder(self, text=None):
        self.placeholder.configure(text=text or self.empty_text)
        self.placeholder.place(relx=0.5, rely=0.4, anchor="center")
        self.placeholder.lift()

    def hide_placeholder(self):
        self.placeholder.place_forget()

    def ready(self):
        return not self.app.busy and not (self.needs_data and self.app.games is None)

    def update_run_button(self):
        missing_data = self.needs_data and self.app.games is None
        self.run_button.set_enabled(not self.app.busy and not missing_data)
        if missing_data and not self.app.busy:
            self.show_message("Load a dataset first: press 'Open dataset' at the top right.")

    def on_data_loaded(self):
        self.show_message("")
        self.show_placeholder()
        self.update_run_button()

    def show_failure(self, error):
        self.show_message(str(error), "error")
        self.app.set_status(f"{self.title}: failed.")

    def field_label(self, parent, text):
        return make_label(parent, text.upper(), "label")


def overview_facts(overview, preprocessing_stats=None):
    # the "key facts" on the overview page
    counts = overview["time_control_counts"]
    shares = counts / counts.sum() * 100
    facts = [
        f"{shares.idxmax().capitalize()} is the most played time control: "
        + "  ·  ".join(f"{name} {share:.0f}%" for name, share in shares.items()) + ".",
        f"A typical game is rated about {overview['median_rating']:,.0f}; 80% of games are between "
        f"{overview['rating_low']:,.0f} and {overview['rating_high']:,.0f}.",
        f"{overview['top_opening']} is the most popular opening ({overview['top_opening_percent']:.1f}% of games).",
        f"{overview['one_game_players_percent']:.0f}% of players appear in only one game, so many players have "
        "very little data.",
        f"{overview['unknown_openings']:,} games have an unknown opening and {overview['missing_post_ratings']:,} "
        "have no post-game rating (left empty, never guessed).",
    ]
    if preprocessing_stats:
        read = preprocessing_stats["games_read"]
        written = preprocessing_stats["games_written"]
        facts.append(f"Preprocessing read {read:,} games and kept {written:,} ({written / read * 100:.1f}%).")
        for reason, count in preprocessing_stats["skipped"].items():
            facts.append(f"Skipped {count:,} games: {reason}.")
    return facts


class OverviewPage(tk.Frame):
    # headline numbers, key facts and two small charts about the loaded dataset
    title = "Overview"

    def __init__(self, parent, app):
        super().__init__(parent, bg=CREAM)
        self.app = app
        page = tk.Frame(self, bg=CREAM)
        page.pack(fill="both", expand=True, padx=30, pady=(12, 10))
        make_label(page, "OVERVIEW", "title").pack(anchor="w")
        self.subtitle = make_label(page, "A quick look at the loaded dataset.", "muted")
        self.subtitle.pack(fill="x")
        self.content = tk.Frame(page, bg=CREAM)
        self.content.pack(fill="both", expand=True, pady=(12, 0))
        self.placeholder = make_label(self.content, "No dataset loaded yet. Press 'Open dataset' at the top right, "
                                                    "or make one in 'Preprocess raw data'.", "muted")
        self.placeholder.place(relx=0.5, rely=0.35, anchor="center")

    def update_run_button(self):
        pass  # no button on this page

    def on_data_loaded(self):
        for child in self.content.winfo_children():
            if child is not self.placeholder:
                child.destroy()
        overview = self.app.overview
        if overview["games"] == 0:
            self.placeholder.configure(text="This dataset has no games in it.")
            return
        self.placeholder.place_forget()
        self.subtitle.configure(text=f"A quick look at {self.app.dataset_name}. "
                                     "Use the pages on the left for the full analyses.")
        self.build_stat_cards(overview)

        lower = tk.Frame(self.content, bg=CREAM)
        lower.pack(fill="both", expand=True, pady=(16, 0))
        lower.columnconfigure(0, weight=2, uniform="lower")
        lower.columnconfigure(1, weight=3, uniform="lower")
        lower.rowconfigure(0, weight=1)
        self.build_facts(lower, overview).grid(row=0, column=0, sticky="nsew", padx=(0, 16))
        self.build_charts(lower, overview).grid(row=0, column=1, sticky="nsew")

    def build_stat_cards(self, overview):
        row = tk.Frame(self.content, bg=CREAM)
        row.pack(fill="x")
        cards = [
            (f"{overview['games']:,}", "games", theme.YELLOW),
            (f"{overview['players']:,}", "players", theme.PINK),
            (date_range_text(overview["first_game"], overview["last_game"]), "played", theme.CYAN),
            (overview["top_opening"] or "-", "most popular opening", theme.LIME),
        ]
        for column, (value, label, colour) in enumerate(cards):
            row.columnconfigure(column, weight=1, uniform="cards")
            card = ShadowBox(row, color=colour, shadow=5)
            card.grid(row=0, column=column, sticky="nsew", padx=(0 if column == 0 else 14, 0))
            inside = tk.Frame(card.inner, bg=colour)
            inside.pack(fill="both", expand=True, padx=14, pady=10)
            value_font = FONTS["app_title"] if len(value) <= 14 else FONTS["profile"]
            tk.Label(inside, text=value, bg=colour, fg=INK, font=value_font, anchor="w").pack(fill="x")
            tk.Label(inside, text=label.upper(), bg=colour, fg=INK, font=FONTS["label"], anchor="w").pack(fill="x")

    def build_facts(self, parent, overview):
        # preprocessing results are only shown if this dataset was just made in the preprocess page
        stats = None
        last = self.app.last_preprocessing
        if last and os.path.abspath(last["path"]) == os.path.abspath(self.app.dataset_path):
            stats = last["stats"]

        card = ShadowBox(parent)
        inside = tk.Frame(card.inner, bg=PAPER)
        inside.pack(fill="both", expand=True, padx=18, pady=14)
        make_label(inside, "KEY FACTS", "label").pack(anchor="w", pady=(0, 8))
        for fact in overview_facts(overview, stats):
            line = tk.Frame(inside, bg=PAPER)
            line.pack(fill="x", pady=4)
            tk.Label(line, text="■", bg=PAPER, fg=INK, font=FONTS["label"]).pack(side="left", anchor="n", padx=(0, 8))
            text = make_label(line, fact, "muted")
            text.pack(side="left", fill="x", expand=True)
            text.bind("<Configure>", lambda event, label=text: label.configure(wraplength=max(event.width - 4, 100)))
        return card

    def build_charts(self, parent, overview):
        column = tk.Frame(parent, bg=CREAM)
        column.rowconfigure(0, weight=1, uniform="charts")
        column.rowconfigure(1, weight=1, uniform="charts")
        column.columnconfigure(0, weight=1)
        with_commas = FuncFormatter(lambda value, position: f"{value:,.0f}")

        # games per time control, one colour per time control
        counts = overview["time_control_counts"]
        figure = Figure(figsize=(6, 2.4), layout="constrained")
        axes = figure.add_subplot()
        bars = axes.barh([name.capitalize() for name in counts.index][::-1], counts.values[::-1])
        axes.set_title("Games per time control")
        axes.xaxis.set_major_formatter(with_commas)
        theme.style_chart(figure)
        for bar, count, colour in zip(bars, counts.values[::-1], [theme.CYAN, theme.PINK, theme.YELLOW]):
            bar.set_facecolor(colour)
            axes.text(bar.get_width(), bar.get_y() + bar.get_height() / 2, f"  {count:,} ({count / counts.sum():.0%})",
                      va="center", fontsize=9, fontweight="bold")
        axes.set_xlim(0, counts.max() * 1.35)
        axes.grid(axis="y", visible=False)
        axes.grid(axis="x", color=INK, alpha=0.12, linestyle="--")
        self.add_chart(column, figure, row=0)

        # spread of game ratings
        figure = Figure(figsize=(6, 2.4), layout="constrained")
        axes = figure.add_subplot()
        axes.hist(self.app.games["GameRating"], bins=50)
        axes.axvline(overview["median_rating"], color=INK, linestyle="--", linewidth=2)
        axes.set_title(f"Game ratings (median {overview['median_rating']:,.0f})")
        axes.set_xlabel("Game rating", fontsize=9)
        axes.yaxis.set_major_formatter(with_commas)
        theme.style_chart(figure, bar_outline=0.6)
        self.add_chart(column, figure, row=1)
        return column

    def add_chart(self, parent, figure, row):
        card = ShadowBox(parent, shadow=5)
        card.grid(row=row, column=0, sticky="nsew", pady=(0, 14) if row == 0 else 0)
        canvas = FigureCanvasTkAgg(figure, master=card.inner)
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=6, pady=6)
        canvas.draw()


class OpeningsPage(BasePage):
    title = "Opening popularity"
    description = ("Openings used in at least 1% of games, for a time control and a range of game ratings "
                   "(the average rating of the two players).")
    button_text = "Show chart"
    empty_text = "Choose the options above and press SHOW CHART."

    def build_inputs(self, parent):
        self.field_label(parent, "Time control").grid(row=0, column=0, sticky="w")
        self.time_control = tk.StringVar(value="all")
        options = [("all", "All")] + [(name, name.capitalize()) for name in TIME_CONTROLS]
        ChoiceGroup(parent, self.time_control, options).grid(row=1, column=0, sticky="w", pady=(8, 0))

        self.field_label(parent, "Game rating").grid(row=0, column=1, sticky="w", padx=(40, 0))
        rating_row = tk.Frame(parent, bg=PAPER)
        rating_row.grid(row=1, column=1, sticky="w", padx=(40, 0), pady=(8, 0))
        digits_only = (self.register(only_digits), "%P")
        make_label(rating_row, "from").pack(side="left")
        box, self.min_rating = bordered_entry(rating_row, width=6, validate="key", validatecommand=digits_only)
        box.pack(side="left", padx=8)
        make_label(rating_row, "to").pack(side="left")
        box, self.max_rating = bordered_entry(rating_row, width=6, validate="key", validatecommand=digits_only)
        box.pack(side="left", padx=8)
        make_label(parent, "Leave a box empty for no limit.", "muted").grid(row=2, column=1, sticky="w",
                                                                            padx=(40, 0), pady=(6, 0))
        for entry in (self.min_rating, self.max_rating):
            entry.bind("<Return>", lambda event: self.run())

    def build_results(self, parent):
        self.canvas = None
        self.toolbar = None

    def run(self):
        if not self.ready():
            return
        time_control = None if self.time_control.get() == "all" else self.time_control.get()
        min_rating = int(self.min_rating.get()) if self.min_rating.get() else None
        max_rating = int(self.max_rating.get()) if self.max_rating.get() else None
        try:
            check_rating_range(min_rating, max_rating)
        except ValueError as error:
            self.show_message(str(error), "error")
            return
        games = self.app.games

        def work():
            table = opening_popularity(games, time_control, min_rating, max_rating)
            return table, len(filter_games(games, time_control, min_rating, max_rating))

        def done(result):
            table, selected = result
            if len(table) == 0:
                self.clear_chart()
                self.show_placeholder("No games match these options. Try a wider rating range.")
                self.show_message("No games found.", "error")
                return
            low = "any" if min_rating is None else min_rating
            high = "any" if max_rating is None else max_rating
            chosen = f"{time_control or 'all time controls'}, rating {low} – {high}"
            figure = Figure(figsize=(9, 5), layout="constrained")
            plot_opening_popularity(table, f"Openings used in at least 1% of games ({chosen})", figure=figure)
            theme.style_chart(figure)
            axes = figure.axes[0]  # smaller labels so the bars get more room
            axes.set_xlabel("")
            axes.set_ylabel("% of games", fontweight="bold")
            axes.tick_params(axis="x", labelsize=9, labelrotation=45)
            self.show_chart(figure)
            self.show_message(f"{selected:,} games  ·  {len(table)} openings  ·  top: {table['Opening'].iloc[0]} "
                              f"({table['Percent'].iloc[0]:.1f}%)", "success")
            self.app.set_status(f"Opening popularity: {chosen}.")

        self.show_message("Working ...", "working")
        self.app.run_in_background("Counting openings ...", work, done, self.show_failure)

    def clear_chart(self):
        if self.canvas is not None:
            self.canvas.get_tk_widget().destroy()
            self.toolbar.destroy()
            self.canvas = None

    def show_chart(self, figure):
        self.clear_chart()
        self.hide_placeholder()
        self.canvas = FigureCanvasTkAgg(figure, master=self.results)
        self.toolbar = NavigationToolbar2Tk(self.canvas, self.results, pack_toolbar=False)  # zoom and save
        self.toolbar.configure(background=PAPER)
        self.toolbar.pack(side="bottom", fill="x")
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        self.canvas.draw()

    def on_data_loaded(self):
        self.clear_chart()
        super().on_data_loaded()


class ImprovedPlayersPage(BasePage):
    title = "Most improved players"
    description = ("Rating after the last game minus rating before the first game, in one time control "
                   "(new accounts start at 1500 and can jump a lot).")
    button_text = "Show top 10"
    button_color = theme.LIME
    empty_text = "Choose a time control and press SHOW TOP 10."

    def build_inputs(self, parent):
        self.field_label(parent, "Time control").pack(anchor="w")
        self.time_control = tk.StringVar(value="blitz")
        options = [(name, name.capitalize()) for name in TIME_CONTROLS]
        ChoiceGroup(parent, self.time_control, options).pack(anchor="w", pady=(8, 0))

    def build_results(self, parent):
        self.table = ResultsTable(parent)

    def run(self):
        if not self.ready():
            return
        games = self.app.games
        time_control = self.time_control.get()

        def done(table):
            if len(table) == 0:
                self.table.pack_forget()
                self.show_placeholder("No players found for this time control.")
                return
            self.hide_placeholder()
            self.table.pack(fill="both", expand=True)
            self.table.show(table, [
                ("Player", "Player", 230, None),
                ("InitialRating", "Before first game", 190, "{:,}"),
                ("FinalRating", "After last game", 180, "{:,}"),
                ("Improvement", "Improvement", 150, "+{:,}"),
                ("GamesPlayed", "Games", 110, "{:,}"),
            ])
            self.show_message(f"Top 10 most improved {time_control} players.", "success")
            self.app.set_status(f"Most improved players: {time_control}.")

        self.show_message("Working ...", "working")
        self.app.run_in_background(f"Finding the most improved {time_control} players ...",
                                   lambda: most_improved_players(games, time_control), done, self.show_failure)

    def on_data_loaded(self):
        self.table.pack_forget()
        super().on_data_loaded()


# how each similarity metric is shown in the gui
# a new metric added to METRICS still works without an entry here (all its columns are shown)
METRIC_INFO = {
    "time-formats": {
        "label": "Time formats",
        "explain": "Compares the percentage of bullet, blitz and rapid games each player plays.",
        "columns": [("Player", "Player", 210, None), ("Distance", "Distance", 110, "{:.2f}"),
                    ("Games", "Games", 90, "{:,}"), ("bullet", "Bullet %", 100, "{:.1f}"),
                    ("blitz", "Blitz %", 100, "{:.1f}"), ("rapid", "Rapid %", 100, "{:.1f}")],
    },
    "black-openings": {
        "label": "Black openings",
        "explain": "Players with the same favourite opening as Black, compared by how often they play it.",
        "columns": [("Player", "Player", 210, None), ("Distance", "Distance", 110, "{:.2f}"),
                    ("Games", "Games as Black", 150, "{:,}"), ("FavouriteOpening", "Favourite opening", 230, None),
                    ("Percent", "% of Black games", 160, "{:.1f}")],
    },
}


def describe_player(games, player, metric_key):
    # one line about the chosen player so the distances make sense
    if metric_key == "time-formats":
        played = games[(games["White"] == player) | (games["Black"] == player)]
        row = time_format_percentages(played).loc[player]
        return (f"{player} played {plural(int(row['Games']), 'game')}:  {row['bullet']:.1f}% bullet  ·  "
                f"{row['blitz']:.1f}% blitz  ·  {row['rapid']:.1f}% rapid")
    if metric_key == "black-openings":
        as_black = games[games["Black"] == player]
        if len(as_black) == 0:
            return ""
        row = favourite_black_openings(as_black).loc[player]
        return (f"{player}'s favourite opening as Black:  {row['FavouriteOpening']}  "
                f"({row['Percent']:.1f}% of {plural(int(row['Games']), 'game')} as Black)")
    return ""


class SimilarPlayersPage(BasePage):
    title = "Similar players"
    description = ("Smaller distance = more similar; ties go to players with more games. "
                   "Double-click a result to look at that player next.")
    button_text = "Find similar"
    button_color = theme.CYAN
    empty_text = "Choose a player and press FIND SIMILAR."

    def build_inputs(self, parent):
        left = tk.Frame(parent, bg=PAPER)
        left.pack(side="left", anchor="n")
        self.field_label(left, "Player").pack(anchor="w", pady=(0, 8))
        self.picker = PlayerPicker(left, on_submit=self.run)
        self.picker.pack(anchor="w")

        right = tk.Frame(parent, bg=PAPER)
        right.pack(side="left", anchor="n", padx=(28, 0), fill="x", expand=True)
        self.field_label(right, "Compare by").pack(anchor="w", pady=(0, 8))
        self.metric = tk.StringVar(value=next(iter(METRICS)))
        # one button per metric, so a new metric in METRICS shows up here automatically
        options = [(key, METRIC_INFO.get(key, {}).get("label", key)) for key in METRICS]
        ChoiceGroup(right, self.metric, options).pack(anchor="w")
        self.metric_explanation = make_label(right, "", "muted", wraplength=380)
        self.metric_explanation.pack(anchor="w", pady=(12, 0))
        self.metric.trace_add("write", lambda *args: self.update_explanation())
        self.update_explanation()

    def update_explanation(self):
        self.metric_explanation.configure(text=METRIC_INFO.get(self.metric.get(), {}).get("explain", ""))

    def build_results(self, parent):
        self.profile = make_label(parent, "", "profile")
        self.table = ResultsTable(parent, height=10)
        self.table.tree.bind("<Double-Button-1>", self.look_at_selected_player)

    def run(self):
        if not self.ready():
            return
        player = self.picker.selected_player()
        if player is None:
            self.show_message("Choose a player from the list first (only players in the dataset can be used).",
                              "error")
            return
        metric_key = self.metric.get()
        games = self.app.games

        def work():
            table = most_similar_players(games, player, METRICS[metric_key])
            return table, describe_player(games, player, metric_key)

        def done(result):
            table, profile = result
            self.hide_placeholder()
            self.profile.configure(text=profile)
            self.profile.pack(anchor="w", pady=(0, 12))
            if len(table) == 0:
                self.table.pack_forget()
                self.show_message(f"No other player can be compared with {player} this way.", "error")
                return
            info = METRIC_INFO.get(metric_key)
            columns = info["columns"] if info else [(column, column, 120, None) for column in table.columns]
            self.table.pack(fill="both", expand=True)
            self.table.show(table, columns)
            self.show_message(f"10 players most similar to {player}.", "success")
            self.app.set_status(f"Similar players: {player} ({metric_key}).")

        self.show_message("Working ...", "working")
        self.app.run_in_background(f"Comparing {player} with every other player ...", work, done, self.show_failure)

    def look_at_selected_player(self, event=None):
        player = self.table.selected_value("Player")
        if player:
            self.picker.set_player(player)
            self.show_message(f"Selected {player}. Press FIND SIMILAR to compare.")

    def on_data_loaded(self):
        self.picker.set_players(self.app.players)
        self.profile.pack_forget()
        self.table.pack_forget()
        super().on_data_loaded()


class PreprocessPage(BasePage):
    title = "Preprocess raw data"
    description = ("Turn a raw Lichess .pgn.zst file (from marko.doko.foo/F2[01]SC/CW2/datasets) into the "
                   "dataset used by the analysis; it is loaded when done.")
    button_text = "Start preprocessing"
    button_color = theme.YELLOW
    empty_text = "Choose the raw file and where to save the dataset, then press START PREPROCESSING."
    needs_data = False

    def build_inputs(self, parent):
        rows = [("Raw Lichess file (.pgn.zst)", os.path.join("data", "raw", "small.pgn.zst"), self.browse_input),
                ("Save the dataset as (.csv)", os.path.join("data", "processed", "games.csv"), self.browse_output)]
        paths = []
        for row, (label, default, browse) in enumerate(rows):
            self.field_label(parent, label).grid(row=row * 2, column=0, sticky="w", pady=(0 if row == 0 else 16, 0))
            path = tk.StringVar(value=default)
            box, _ = bordered_entry(parent, width=40, textvariable=path)
            box.grid(row=row * 2 + 1, column=0, sticky="we", pady=(8, 0))
            BrutalButton(parent, "Browse...", browse, color=PAPER, small=True).grid(
                row=row * 2 + 1, column=1, padx=(14, 0), pady=(8, 0), sticky="w")
            paths.append(path)
        self.input_path, self.output_path = paths
        parent.columnconfigure(0, weight=1)

    def build_results(self, parent):
        self.output = tk.Text(parent, height=12, relief="flat", background=theme.PAPER_ALT, foreground=INK,
                              padx=14, pady=12, font=FONTS["mono"], highlightthickness=0, state="disabled")

    def browse_input(self):
        path = filedialog.askopenfilename(parent=self, title="Choose a raw Lichess file",
                                          filetypes=[("Zstandard PGN", "*.zst"), ("All files", "*.*")])
        if path:
            self.input_path.set(path)

    def browse_output(self):
        path = filedialog.asksaveasfilename(parent=self, title="Save the dataset as", defaultextension=".csv",
                                            filetypes=[("CSV files", "*.csv")])
        if path:
            self.output_path.set(path)

    def on_data_loaded(self):
        # this page does not use the loaded data, so the last summary stays on screen
        self.update_run_button()

    def show_output(self, text):
        self.hide_placeholder()
        self.output.pack(fill="both", expand=True)
        self.output.configure(state="normal")
        self.output.delete("1.0", "end")
        self.output.insert("end", text)
        self.output.configure(state="disabled")

    def run(self):
        if not self.ready():
            return
        input_path = self.input_path.get().strip()
        output_path = self.output_path.get().strip()
        if not input_path or not output_path:
            self.show_message("Choose both the raw file and where to save the dataset.", "error")
            return

        def done(stats):
            self.show_output(stats_summary(stats) + f"\n\nSaved to {output_path}")
            if stats["games_written"] == 0:
                self.show_message("Finished, but no usable games were found in this file.", "error")
                return
            self.show_message("Done! The new dataset is now loaded (see Overview).", "success")
            self.app.last_preprocessing = {"path": output_path, "stats": stats}
            self.app.load_data(output_path, then_show="overview")

        self.show_message("Working ... this can take a while for big files.", "working")
        self.app.run_in_background(f"Preprocessing {input_path} ...", lambda: preprocess(input_path, output_path),
                                   done, self.show_failure)
