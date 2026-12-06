"""
Makes the charts in results/ from the processed CSV.

Run after preprocessing:
    python make_results.py

It also prints the numbers used in results/RESULTS.md.
"""

import os

import matplotlib
matplotlib.use("Agg")  # draw to files only, no windows
import matplotlib.pyplot as plt

from src.analytics.improvements import most_improved_players
from src.analytics.openings import opening_popularity, plot_opening_popularity
from src.utils.data_loader import load_games
from src.utils.validators import TIME_CONTROLS

RESULTS_FOLDER = "results"

# Same colours everywhere: one fixed colour per time control
BLUE = "#257de0"
COLOURS = {"bullet": "#257de0", "blitz": "#f47230", "rapid": "#00b894"}
EXTRA_COLOURS = ["#257de0", "#f47230", "#00b894", "#6a4ce2"]

plt.rcParams.update({
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.color": "#e5e5e5",
    "axes.axisbelow": True,
    "figure.dpi": 110,
})


def save(figure, file_name):
    path = os.path.join(RESULTS_FOLDER, file_name)
    figure.savefig(path, bbox_inches="tight")
    plt.close(figure)
    print("Saved", path)


def chart_time_controls(games):
    counts = games["TimeControl"].value_counts().reindex(TIME_CONTROLS)
    percents = counts / counts.sum() * 100

    figure, axes = plt.subplots(figsize=(7, 4))
    axes.bar(counts.index, counts.values, color=[COLOURS[name] for name in counts.index])
    for x, (count, percent) in enumerate(zip(counts.values, percents.values)):
        axes.text(x, count, f"{count:,}\n({percent:.0f}%)", ha="center", va="bottom")
    axes.set_ylim(0, counts.max() * 1.2)
    axes.set_title("Games per time control")
    axes.set_ylabel("Number of games")
    save(figure, "time_controls.png")
    print("Time controls:", counts.to_dict(), percents.round(1).to_dict())


def chart_ratings(games):
    ratings = games["GameRating"]

    figure, axes = plt.subplots(figsize=(8, 4))
    axes.hist(ratings, bins=60, color=BLUE)
    axes.axvline(ratings.median(), color="black", linestyle="--", linewidth=1,
                 label=f"median = {ratings.median():.0f}")
    axes.legend(frameon=False)
    axes.set_title("Game rating (average of both players)")
    axes.set_xlabel("Game rating")
    axes.set_ylabel("Number of games")
    save(figure, "game_ratings.png")
    print("Game rating median:", ratings.median(), "middle 80%:", ratings.quantile([0.1, 0.9]).tolist())


def chart_games_per_hour(games):
    # Only complete days (the last day in the file stops part-way through)
    days = games["Timestamp"].dt.date
    complete = games[days < days.max()]
    number_of_days = complete["Timestamp"].dt.date.nunique()
    per_hour = complete["Timestamp"].dt.hour.value_counts().sort_index() / number_of_days

    figure, axes = plt.subplots(figsize=(8, 4))
    axes.bar(per_hour.index, per_hour.values, color=BLUE)
    axes.set_title(f"Average games per hour of the day (UTC, {number_of_days} full days)")
    axes.set_xlabel("Hour (UTC)")
    axes.set_ylabel("Games per hour")
    axes.set_xticks(range(0, 24, 2))
    save(figure, "games_per_hour.png")
    print("Busiest hour:", per_hour.idxmax(), "quietest hour:", per_hour.idxmin(),
          "ratio:", round(per_hour.max() / per_hour.min(), 1))


def chart_openings_all(games):
    table = opening_popularity(games)
    save(plot_opening_popularity(table, "Openings used in at least 1% of all games"), "openings_all.png")
    print("Openings >= 1%:", len(table), "covering", round(table["Percent"].sum(), 1), "% of games")
    print(table.head(5).to_string(index=False))


def chart_openings_by_time_control(games):
    top = opening_popularity(games)["Opening"].head(8).tolist()

    figure, axes = plt.subplots(figsize=(11, 5))
    bar_width = 0.27
    for i, time_control in enumerate(TIME_CONTROLS):
        table = opening_popularity(games, time_control, min_percent=0).set_index("Opening")
        percents = [table["Percent"].get(name, 0) for name in top]
        positions = [x + (i - 1) * bar_width for x in range(len(top))]
        axes.bar(positions, percents, width=bar_width - 0.03, color=COLOURS[time_control], label=time_control)
        print(time_control, dict(zip(top, percents)))

    axes.set_xticks(range(len(top)))
    axes.set_xticklabels(top, rotation=30, ha="right")
    axes.set_ylabel("% of games")
    axes.set_title("The 8 most popular openings, by time control")
    axes.legend(frameon=False)
    save(figure, "openings_by_time_control.png")


def chart_openings_by_rating(games):
    bands = [(0, 1000), (1000, 1250), (1250, 1500), (1500, 1750), (1750, 2000),
             (2000, 2250), (2250, 2500), (2500, 4000)]
    labels = ["<1000", "1000-1249", "1250-1499", "1500-1749", "1750-1999", "2000-2249", "2250-2499", "2500+"]
    openings = ["Sicilian Defense", "Queen's Pawn Game", "French Defense", "Caro-Kann Defense"]

    figure, axes = plt.subplots(figsize=(10, 5))
    for colour, opening in zip(EXTRA_COLOURS, openings):
        percents = []
        for low, high in bands:
            # max_rating is inclusive, so stop just below the next band
            table = opening_popularity(games, None, low, high - 0.5, min_percent=0).set_index("Opening")
            percents.append(table["Percent"].get(opening, 0))
        axes.plot(labels, percents, color=colour, linewidth=2, marker="o", markersize=7, label=opening)
        print(opening, dict(zip(labels, percents)))

    axes.set_title("Popularity of the top 4 openings at different game ratings")
    axes.set_xlabel("Game rating")
    axes.set_ylabel("% of games in that rating band")
    axes.tick_params(axis="x", labelrotation=30)
    axes.legend(frameon=False, loc="upper left")
    save(figure, "openings_by_rating.png")


def chart_most_improved(games, time_control):
    table = most_improved_players(games, time_control).iloc[::-1]  # biggest at the top

    figure, axes = plt.subplots(figsize=(9, 5))
    for y, row in enumerate(table.itertuples()):
        axes.plot([row.InitialRating, row.FinalRating], [y, y], color="#b0b0b0", linewidth=2, zorder=1)
    axes.scatter(table["InitialRating"], range(len(table)), color="#b0b0b0", s=60, zorder=2, label="initial rating")
    axes.scatter(table["FinalRating"], range(len(table)), color=COLOURS[time_control], s=60, zorder=2,
                 label="final rating")
    for y, row in enumerate(table.itertuples()):
        games_text = "1 game" if row.GamesPlayed == 1 else f"{row.GamesPlayed} games"
        axes.text(row.FinalRating + 25, y, f"+{row.Improvement} ({games_text})", va="center")

    axes.set_yticks(range(len(table)))
    axes.set_yticklabels(table["Player"])
    axes.set_xlim(table["InitialRating"].min() - 100, table["FinalRating"].max() + 450)
    axes.set_title(f"Top 10 most improved players: {time_control}")
    axes.set_xlabel("Rating")
    axes.legend(frameon=False, loc="lower right")
    save(figure, f"most_improved_{time_control}.png")

    new_accounts = (table["InitialRating"] == 1500).sum()
    print(f"{time_control}: top improvement {table['Improvement'].max()}, "
          f"{new_accounts}/10 started at 1500, median games {table['GamesPlayed'].median()}")


def main():
    os.makedirs(RESULTS_FOLDER, exist_ok=True)
    games = load_games("data/processed/games.csv")
    print(f"Loaded {len(games):,} games")

    chart_time_controls(games)
    chart_ratings(games)
    chart_games_per_hour(games)
    chart_openings_all(games)
    chart_openings_by_time_control(games)
    chart_openings_by_rating(games)
    for time_control in TIME_CONTROLS:
        chart_most_improved(games, time_control)


if __name__ == "__main__":
    main()
