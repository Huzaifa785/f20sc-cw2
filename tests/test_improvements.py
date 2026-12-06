"""Tests for the most improved players. Run with: python -m pytest tests/test_improvements.py -v"""

import pandas as pd
import pytest

from src.analytics.improvements import most_improved_players


def make_games(rows):
    """rows: list of (white, black, white_elo, black_elo, white_post, black_post, time_control, timestamp)"""
    games = pd.DataFrame(rows, columns=["White", "Black", "WhiteElo", "BlackElo", "WhitePostElo",
                                        "BlackPostElo", "TimeControl", "Timestamp"])
    games["WhitePostElo"] = games["WhitePostElo"].astype("Int64")
    games["BlackPostElo"] = games["BlackPostElo"].astype("Int64")
    games["Timestamp"] = pd.to_datetime(games["Timestamp"])
    return games


def test_improvement_uses_first_pre_rating_and_last_post_rating():
    games = make_games([
        # alice plays White, then Black: 1500 -> 1510, then 1510 -> 1525
        ("alice", "bob", 1500, 1600, 1510, 1590, "blitz", "2026-08-01 10:00:00"),
        ("carol", "alice", 1700, 1510, 1690, 1525, "blitz", "2026-08-01 11:00:00"),
    ])
    table = most_improved_players(games, "blitz")
    alice = table[table["Player"] == "alice"].iloc[0]
    assert alice["InitialRating"] == 1500
    assert alice["FinalRating"] == 1525
    assert alice["Improvement"] == 25
    assert alice["GamesPlayed"] == 2


def test_games_are_put_in_time_order_first():
    # The later game comes first in the table, like in the real file
    games = make_games([
        ("alice", "bob", 1520, 1600, 1530, 1590, "blitz", "2026-08-02 10:00:00"),
        ("alice", "bob", 1500, 1610, 1520, 1600, "blitz", "2026-08-01 10:00:00"),
    ])
    alice = most_improved_players(games, "blitz").set_index("Player").loc["alice"]
    assert alice["InitialRating"] == 1500
    assert alice["FinalRating"] == 1530


def test_only_the_selected_time_control_counts():
    games = make_games([
        ("alice", "bob", 1500, 1500, 1600, 1400, "blitz", "2026-08-01 10:00:00"),
        ("alice", "bob", 1200, 1200, 1210, 1190, "bullet", "2026-08-01 11:00:00"),
    ])
    alice = most_improved_players(games, "bullet").set_index("Player").loc["alice"]
    assert alice["Improvement"] == 10
    assert alice["GamesPlayed"] == 1


def test_sorted_by_improvement_and_limited_to_top_n():
    rows = [(f"player{i}", f"opponent{i}", 1500, 1500, 1500 + i, 1500 - i, "rapid", "2026-08-01 10:00:00")
            for i in range(15)]
    table = most_improved_players(make_games(rows), "rapid")
    assert len(table) == 10
    assert table["Player"].iloc[0] == "player14"
    assert list(table["Improvement"]) == sorted(table["Improvement"], reverse=True)


def test_missing_last_post_rating_uses_last_known_one():
    games = make_games([
        ("alice", "bob", 1500, 1500, 1520, 1480, "blitz", "2026-08-01 10:00:00"),
        ("alice", "bob", 1520, 1480, None, None, "blitz", "2026-08-01 11:00:00"),  # no rating diff
    ])
    alice = most_improved_players(games, "blitz").set_index("Player").loc["alice"]
    assert alice["FinalRating"] == 1520
    assert alice["GamesPlayed"] == 2


def test_player_with_no_known_post_rating_is_left_out():
    games = make_games([("alice", "bob", 1500, 1500, None, None, "blitz", "2026-08-01 10:00:00")])
    assert len(most_improved_players(games, "blitz")) == 0


def test_invalid_time_control_is_rejected():
    games = make_games([("alice", "bob", 1500, 1500, 1510, 1490, "blitz", "2026-08-01 10:00:00")])
    with pytest.raises(ValueError):
        most_improved_players(games, "all")   # ratings differ per time control
    with pytest.raises(ValueError):
        most_improved_players(games, "classical")
