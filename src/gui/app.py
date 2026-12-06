# main gui window, started by running "python cw2.py" with no arguments
#
# header at the top (loaded dataset + open button), sidebar on the left, one page per task
# and a status bar at the bottom. the loaded games are shared by all pages, and slow work
# runs in a background thread so the window does not freeze

import os
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from src.analytics.overview import dataset_overview
from src.analytics.similarity import all_players
from src.gui import theme
from src.gui.screens import (ImprovedPlayersPage, OpeningsPage, OverviewPage, PreprocessPage, SimilarPlayersPage,
                             date_range_text)
from src.gui.theme import CREAM, FONTS, INK, PAPER
from src.gui.widgets import BrutalButton, ShadowBox, make_label
from src.utils.data_loader import load_games

DEFAULT_DATA = os.path.join("data", "processed", "games.csv")


class ChessAnalyticsApp(tk.Tk):
    NAVIGATION = [
        ("DATASET", [("overview", "Overview"), ("preprocess", "Preprocess raw data")]),
        ("ANALYSE", [("openings", "Opening popularity"), ("improved", "Most improved players"),
                     ("similar", "Similar players")]),
    ]

    def __init__(self):
        super().__init__()
        self.title("Chess Data Analytics - F20SC CW2")
        width = min(1500, self.winfo_screenwidth() - 40)
        height = min(1000, self.winfo_screenheight() - 70)
        self.geometry(f"{width}x{height}+20+10")
        self.minsize(1360, 720)  # smallest size where nothing gets cut off
        theme.setup_theme(self)

        self.games = None
        self.players = []
        self.overview = None
        self.dataset_path = None
        self.dataset_name = ""
        self.last_preprocessing = None  # path and stats of the last preprocessing run
        self.busy = False

        self.build_header()
        self.build_status_bar()  # packed before the body so it stays at the bottom
        body = tk.Frame(self, bg=CREAM)
        body.pack(fill="both", expand=True)
        self.build_sidebar(body)
        page_area = tk.Frame(body, bg=CREAM)
        page_area.pack(side="left", fill="both", expand=True)
        page_area.rowconfigure(0, weight=1)
        page_area.columnconfigure(0, weight=1)

        self.pages = {
            "overview": OverviewPage(page_area, self),
            "openings": OpeningsPage(page_area, self),
            "improved": ImprovedPlayersPage(page_area, self),
            "similar": SimilarPlayersPage(page_area, self),
            "preprocess": PreprocessPage(page_area, self),
        }
        for page in self.pages.values():
            page.grid(row=0, column=0, sticky="nsew")  # pages are stacked, show_page raises one
        self.current_page = None

    def build_header(self):
        header = tk.Frame(self, bg=theme.YELLOW)
        header.pack(fill="x")
        tk.Frame(self, bg=INK, height=4).pack(fill="x")

        titles = tk.Frame(header, bg=theme.YELLOW)
        titles.pack(side="left", padx=24, pady=10)
        make_label(titles, "♞ CHESS DATA ANALYTICS", "app_title").pack(anchor="w")
        make_label(titles, "Lichess games  ·  F20SC Coursework 2", "label").pack(anchor="w")

        BrutalButton(header, "Open dataset", self.choose_dataset, small=True).pack(side="right", padx=(0, 24), pady=10)
        card = ShadowBox(header, shadow=4)
        card.pack(side="right", padx=(0, 18), pady=10)
        inside = tk.Frame(card.inner, bg=PAPER)
        inside.pack(padx=12, pady=5)
        self.dataset_label = make_label(inside, "NO DATASET LOADED", "label")
        self.dataset_label.pack(anchor="w")
        self.dataset_details = make_label(inside, "Open a CSV, or make one in 'Preprocess raw data'.", "muted")
        self.dataset_details.pack(anchor="w")

    def build_sidebar(self, parent):
        sidebar = tk.Frame(parent, bg=CREAM)
        sidebar.pack(side="left", fill="y")
        tk.Frame(parent, bg=INK, width=4).pack(side="left", fill="y")

        self.nav_buttons = {}
        for section, items in self.NAVIGATION:
            make_label(sidebar, section, "section").pack(anchor="w", padx=22, pady=(22, 8))
            for key, label in items:
                button = BrutalButton(sidebar, label, lambda key=key: self.show_page(key), color=PAPER, anchor="w")
                button.label.configure(font=FONTS["nav"], padx=16, pady=10)
                button.pack(fill="x", padx=(18, 22), pady=(0, 10))
                self.nav_buttons[key] = button

    def build_status_bar(self):
        bar = tk.Frame(self, bg=INK)
        bar.pack(side="bottom", fill="x")
        self.status = tk.Label(bar, text="READY.", bg=INK, fg=theme.YELLOW, font=FONTS["status"], anchor="w")
        self.status.pack(side="left", padx=18, pady=7)
        self.spinner = ttk.Progressbar(bar, mode="indeterminate", length=180, style="Brutal.Horizontal.TProgressbar")

    def show_page(self, key):
        for name, button in self.nav_buttons.items():
            button.color = theme.CYAN if name == key else PAPER
            button.set_color(button.color)
            button.set_state("pressed" if name == key else "raised")
        self.current_page = self.pages[key]
        self.current_page.tkraise()

    def set_status(self, text):
        self.status.configure(text=text.upper())

    def run_in_background(self, message, work, on_success, on_error):
        # runs work() in a thread, then on_success(result) or on_error(error) back in the gui thread
        # work() must not touch any widgets because tkinter is not thread safe
        if self.busy:
            return
        self.set_busy(True, message)
        outcome = {}

        def worker():
            try:
                outcome["result"] = work()
            except Exception as error:  # shown in the gui instead of being lost in the thread
                outcome["error"] = error

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()

        def check():
            if thread.is_alive():
                self.after(100, check)
                return
            self.set_busy(False, "Ready.")
            if "error" in outcome:
                on_error(outcome["error"])
            else:
                on_success(outcome["result"])

        self.after(100, check)

    def set_busy(self, busy, message):
        self.busy = busy
        self.set_status(message)
        self.config(cursor="watch" if busy else "")
        if busy:
            self.spinner.pack(side="right", padx=18)
            self.spinner.start(12)
        else:
            self.spinner.stop()
            self.spinner.pack_forget()
        for page in self.pages.values():
            page.update_run_button()

    def choose_dataset(self):
        path = filedialog.askopenfilename(parent=self, title="Open a preprocessed dataset",
                                          filetypes=[("CSV files", "*.csv"), ("All files", "*.*")])
        if path:
            self.load_data(path)

    def load_data(self, path, then_show=None):
        def work():
            games = load_games(path)
            return games, all_players(games), dataset_overview(games)

        def loaded(result):
            self.games, self.players, self.overview = result
            self.dataset_path = path
            self.dataset_name = os.path.basename(path)
            self.dataset_label.configure(text=f"DATASET: {self.dataset_name.upper()}")
            details = f"{len(self.games):,} games  ·  {len(self.players):,} players"
            if len(self.games) > 0:
                details += "  ·  " + date_range_text(self.overview["first_game"], self.overview["last_game"])
            self.dataset_details.configure(text=details)
            self.set_status(f"Loaded {path}")
            for page in self.pages.values():
                page.on_data_loaded()
            if then_show:
                self.show_page(then_show)

        def failed(error):
            self.set_status("Could not open the dataset.")
            messagebox.showerror("Could not open the dataset", str(error), parent=self)

        self.run_in_background(f"Loading {path} ...", work, loaded, failed)

    def report_callback_exception(self, exc_type, exc_value, exc_traceback):
        # any error we did not expect is shown, and the program keeps running
        self.set_busy(False, "Something went wrong.")
        messagebox.showerror("Unexpected error", f"{exc_type.__name__}: {exc_value}", parent=self)


def run_gui():
    app = ChessAnalyticsApp()
    if os.path.isfile(DEFAULT_DATA):
        app.show_page("overview")
        app.after(200, lambda: app.load_data(DEFAULT_DATA))
    else:
        app.show_page("preprocess")  # no data yet, so start with preprocessing
    app.mainloop()
