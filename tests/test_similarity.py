# tests for player similarity, run with: python -m pytest tests/test_similarity.py -v

import math

import pandas as pd
import pytest

from src.analytics.similarity import (
    METRICS, black_opening_distance, favourite_black_openings, most_similar_players,
    time_format_distance, time_format_percentages,
)


def make_games(rows):
    # rows: list of (white, black, time_control, opening)
    return pd.DataFrame(rows, columns=["White", "Black", "TimeControl", "Opening"])


GAMES = make_games([
    # alice: 2 bullet, 2 blitz -> 50% bullet, 50% blitz
    ("alice", "x", "bullet", "A"), ("x", "alice", "bullet", "A"),
    ("alice", "x", "blitz", "A"), ("x", "alice", "blitz", "B"),
    # bob: 1 bullet, 1 blitz -> same as alice
    ("bob", "y", "bullet", "A"), ("bob", "y", "blitz", "A"),
    # carol: 2 rapid -> very different
    ("carol", "y", "rapid", "A"), ("carol", "y", "rapid", "A"),
])


def test_time_format_percentages():
    percentages = time_format_percentages(GAMES)
    assert percentages.loc["alice", ["bullet", "blitz", "rapid"]].tolist() == [50.0, 50.0, 0.0]
    assert percentages.loc["alice", "Games"] == 4


def test_time_format_distance_uses_euclidean_formula():
    distances = time_format_distance(GAMES, "alice")
    assert "alice" not in distances.index          # never compared with themselves
    assert distances.loc["bob", "Distance"] == 0
    # carol is (0, 0, 100), alice is (50, 50, 0)
    assert distances.loc["carol", "Distance"] == pytest.approx(math.sqrt(50**2 + 50**2 + 100**2))


def test_favourite_black_opening():
    games = make_games([
        ("x", "dave", "blitz", "French"), ("x", "dave", "blitz", "French"),
        ("x", "dave", "blitz", "French"), ("x", "dave", "blitz", "Sicilian"),
        ("dave", "x", "blitz", "Sicilian"),  # games as White do not count
    ])
    favourite = favourite_black_openings(games).loc["dave"]
    assert favourite["FavouriteOpening"] == "French"
    assert favourite["Percent"] == 75.0
    assert favourite["Games"] == 4


def test_black_opening_distance_only_compares_same_favourite():
    games = make_games([
        ("x", "dave", "blitz", "French"), ("x", "dave", "blitz", "Sicilian"),   # French 50% (tie -> French)
        ("x", "erin", "blitz", "French"),                                         # French 100%
        ("x", "fred", "blitz", "Sicilian"),                                       # Sicilian: not compared
    ])
    distances = black_opening_distance(games, "dave")
    assert list(distances.index) == ["erin"]
    assert distances.loc["erin", "Distance"] == 50.0


def test_player_without_black_games_gives_error():
    with pytest.raises(ValueError, match="not played any games as Black"):
        most_similar_players(GAMES, "bob", METRICS["black-openings"])


def test_most_similar_players_sorts_and_limits():
    result = most_similar_players(GAMES, "alice", METRICS["time-formats"], top_n=2)
    # x (4 games) and bob (2 games) are both 50% bullet / 50% blitz like alice:
    # same distance 0, so the one with more games comes first
    assert list(result["Player"]) == ["x", "bob"]
    assert list(result["Distance"]) == [0, 0]
    assert list(result.columns[:3]) == ["Player", "Distance", "Games"]


def test_unknown_player_gives_error_with_hint():
    with pytest.raises(ValueError, match="Did you mean 'alice'"):
        most_similar_players(GAMES, "ALICE", METRICS["time-formats"])


def test_a_new_metric_works_without_changing_the_sorting_function():
    # Modularity (coursework 2.4): any function with the metric shape can be passed in
    def games_played_difference(games, player):
        counts = pd.concat([games["White"], games["Black"]]).value_counts()
        others = counts.drop(index=player)
        return pd.DataFrame({"Distance": (others - counts[player]).abs(), "Games": others})

    result = most_similar_players(GAMES, "carol", games_played_difference)
    assert result.loc[0, "Player"] == "bob"  # bob and carol both played 2 games
