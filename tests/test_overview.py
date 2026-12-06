# tests for the dataset overview, run with: python -m pytest tests/test_overview.py -v

import pandas as pd

from src.analytics.overview import dataset_overview

COLUMNS = ["White", "Black", "WhitePostElo", "BlackPostElo", "GameRating", "Opening", "TimeControl", "Timestamp"]


def make_games(rows):
    games = pd.DataFrame(rows, columns=COLUMNS)
    games["WhitePostElo"] = games["WhitePostElo"].astype("Int64")
    games["BlackPostElo"] = games["BlackPostElo"].astype("Int64")
    games["Timestamp"] = pd.to_datetime(games["Timestamp"])
    return games


GAMES = make_games([
    ("alice", "bob", 1510, 1490, 1500.0, "French Defense", "blitz", "2026-08-01 10:00:00"),
    ("alice", "carol", None, None, 1600.0, "French Defense", "blitz", "2026-08-02 10:00:00"),
    ("dave", "alice", 1405, 1395, 1400.0, "Unknown", "bullet", "2026-08-03 10:00:00"),
])


def test_counts_and_dates():
    overview = dataset_overview(GAMES)
    assert overview["games"] == 3
    assert overview["players"] == 4
    assert overview["first_game"] == pd.Timestamp("2026-08-01 10:00:00")
    assert overview["last_game"] == pd.Timestamp("2026-08-03 10:00:00")
    assert overview["time_control_counts"].to_dict() == {"bullet": 1, "blitz": 2, "rapid": 0}


def test_ratings_openings_and_missing_values():
    overview = dataset_overview(GAMES)
    assert overview["median_rating"] == 1500.0
    assert overview["top_opening"] == "French Defense"      # "Unknown" is never the top opening
    assert round(overview["top_opening_percent"], 1) == 66.7
    assert overview["unknown_openings"] == 1
    assert overview["missing_post_ratings"] == 1
    assert overview["one_game_players_percent"] == 75.0      # bob, carol and dave played once


def test_empty_dataset():
    overview = dataset_overview(make_games([]))
    assert overview["games"] == 0
    assert overview["top_opening"] is None
    assert overview["median_rating"] is None
