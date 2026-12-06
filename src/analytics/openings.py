"""
A. Opening popularity.

Shows which openings are used in at least 1% of the selected games,
for a chosen time control and game-rating range.
"""

import matplotlib.pyplot as plt

from src.utils.validators import check_rating_range, check_time_control


def filter_games(games, time_control=None, min_rating=None, max_rating=None):
    """Keep only games with the given time control and a GameRating inside
    [min_rating, max_rating]. None means no limit (time_control=None means all)."""
    if time_control is not None:
        check_time_control(time_control)
    check_rating_range(min_rating, max_rating)

    selected = games
    if time_control is not None:
        selected = selected[selected["TimeControl"] == time_control]
    if min_rating is not None:
        selected = selected[selected["GameRating"] >= min_rating]
    if max_rating is not None:
        selected = selected[selected["GameRating"] <= max_rating]
    return selected


def opening_popularity(games, time_control=None, min_rating=None, max_rating=None, min_percent=1.0):
    """Return a table of openings used in at least min_percent % of the selected games.

    Columns: Opening, Games, Percent. Sorted from most to least popular.
    Returns an empty table if no games match the filters.
    """
    selected = filter_games(games, time_control, min_rating, max_rating)

    counts = selected["Opening"].value_counts()
    table = counts.rename_axis("Opening").reset_index(name="Games")
    table["Percent"] = (table["Games"] / len(selected) * 100).round(2)
    return table[table["Percent"] >= min_percent].reset_index(drop=True)


def plot_opening_popularity(table, title="Opening popularity"):
    """Bar chart of the table from opening_popularity, with the percentage on the y-axis.

    Returns a matplotlib Figure: the CLI shows or saves it, the GUI can embed it.
    """
    figure, axes = plt.subplots(figsize=(11, 6), layout="constrained")

    axes.bar(table["Opening"], table["Percent"], color="#257de0")
    axes.set_title(title)
    axes.set_xlabel("Opening")
    axes.set_ylabel("% of selected games")
    axes.tick_params(axis="x", labelrotation=60)
    for label in axes.get_xticklabels():
        label.set_horizontalalignment("right")
    axes.grid(axis="y", color="#e5e5e5")
    axes.set_axisbelow(True)
    axes.spines[["top", "right"]].set_visible(False)
    return figure
