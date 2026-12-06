"""Tests for opening popularity. Run with: python -m pytest tests/test_openings.py -v"""

import matplotlib
matplotlib.use("Agg")  # no chart windows during tests
import pandas as pd
import pytest

from src.analytics.openings import filter_games, opening_popularity, plot_opening_popularity


def make_games(rows):
    """rows: list of (opening, time_control, game_rating)"""
    return pd.DataFrame(rows, columns=["Opening", "TimeControl", "GameRating"])


# 100 games so that 1 game = 1%
GAMES = make_games(
    [("Sicilian Defense", "blitz", 1500.0)] * 50
    + [("French Defense", "blitz", 2000.0)] * 30
    + [("Italian Game", "bullet", 1200.0)] * 19
    + [("Rare Opening", "rapid", 1800.0)] * 1
)


def test_filter_by_time_control_and_rating():
    assert len(filter_games(GAMES, "blitz")) == 80
    assert len(filter_games(GAMES, min_rating=1500)) == 81  # no time control = all
    assert len(filter_games(GAMES, "blitz", min_rating=1600, max_rating=2000)) == 30  # range includes 2000


def test_percentages_of_all_games():
    table = opening_popularity(GAMES)
    assert list(table["Opening"]) == ["Sicilian Defense", "French Defense", "Italian Game", "Rare Opening"]
    assert list(table["Percent"]) == [50.0, 30.0, 19.0, 1.0]  # exactly 1% is still shown


def test_percentages_are_of_the_selected_games_only():
    table = opening_popularity(GAMES, "blitz")
    assert list(table["Percent"]) == [62.5, 37.5]  # 50/80 and 30/80


def test_openings_under_one_percent_are_hidden():
    games = make_games([("Common", "blitz", 1500.0)] * 199 + [("Rare", "blitz", 1500.0)])
    table = opening_popularity(games)  # Rare is 0.5%
    assert list(table["Opening"]) == ["Common"]


def test_no_matching_games_gives_empty_table():
    table = opening_popularity(GAMES, "rapid", min_rating=2500)
    assert len(table) == 0


def test_invalid_inputs_are_rejected():
    with pytest.raises(ValueError):
        opening_popularity(GAMES, "classical")
    with pytest.raises(ValueError):
        opening_popularity(GAMES, "all")  # leave it out instead
    with pytest.raises(ValueError):
        opening_popularity(GAMES, "blitz", min_rating=2000, max_rating=1000)
    with pytest.raises(ValueError):
        opening_popularity(GAMES, "blitz", min_rating=-5)


def test_chart_has_one_bar_per_opening():
    figure = plot_opening_popularity(opening_popularity(GAMES))
    axes = figure.axes[0]
    assert len(axes.patches) == 4
    assert axes.get_ylabel() == "% of selected games"
