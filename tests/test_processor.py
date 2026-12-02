"""Tests for the preprocessing module. Run with: python -m pytest tests/test_processor.py -v"""

import csv

import pytest
import zstandard

from src.preprocessing.processor import (
    COLUMNS, get_game_rating, get_main_opening, get_post_rating,
    get_time_control_category, get_timestamp, preprocess, process_game,
)

# Headers of a real game from small.pgn.zst
GAME = {
    "White": "DevaanshT", "Black": "chessithebest",
    "WhiteElo": "1372", "BlackElo": "1376",
    "WhiteRatingDiff": "-8", "BlackRatingDiff": "+9",
    "Opening": "Modern Defense", "TimeControl": "60+0",
    "UTCDate": "2026.08.01", "UTCTime": "00:00:01",
}


def make_zst_file(folder, games):
    """Write the given list of header dicts as a compressed PGN file and return its path."""
    text = ""
    for headers in games:
        for name, value in headers.items():
            text += f'[{name} "{value}"]\n'
        text += "\n1. e4 e5 *\n\n"
    path = folder / "games.pgn.zst"
    path.write_bytes(zstandard.ZstdCompressor().compress(text.encode()))
    return path


def test_ratings():
    assert get_post_rating(1372, -8) == 1364
    assert get_post_rating(1376, 9) == 1385
    assert get_post_rating(1500, None) is None   # missing diff is not guessed
    assert get_game_rating(1372, 1376) == 1374.0
    assert get_game_rating(1768, 1887) == 1827.5


def test_opening():
    assert get_main_opening("Englund Gambit: Stockholm Variation") == "Englund Gambit"
    assert get_main_opening("Modern Defense") == "Modern Defense"
    assert get_main_opening("?") == "Unknown"
    assert get_main_opening(None) == "Unknown"


def test_time_control_categories():
    assert get_time_control_category("60+0") == "bullet"
    assert get_time_control_category("180+2") == "blitz"   # 180 + 40*2 = 260
    assert get_time_control_category("600+5") == "rapid"
    # values exactly on a boundary go into the higher category
    assert get_time_control_category("30+0") == "bullet"
    assert get_time_control_category("180+0") == "blitz"
    assert get_time_control_category("480+0") == "rapid"


def test_unsupported_time_controls():
    assert get_time_control_category("15+0") is None    # UltraBullet
    assert get_time_control_category("1500+0") is None  # Classical
    assert get_time_control_category("-") is None       # correspondence


def test_timestamp():
    assert get_timestamp("2026.08.01", "00:00:01") == "2026-08-01 00:00:01"
    assert get_timestamp("2026.02.30", "12:00:00") is None
    assert get_timestamp("2026.08.01", "25:00:00") is None


def test_process_valid_game():
    row, reason = process_game(GAME)
    assert reason is None
    assert row == {
        "White": "DevaanshT", "Black": "chessithebest",
        "WhiteElo": 1372, "BlackElo": 1376,
        "WhitePostElo": 1364, "BlackPostElo": 1385, "GameRating": 1374.0,
        "Opening": "Modern Defense", "TimeControl": "bullet",
        "Timestamp": "2026-08-01 00:00:01",
    }


def test_game_without_rating_diffs_is_kept():
    game = dict(GAME)
    del game["WhiteRatingDiff"], game["BlackRatingDiff"]
    row, reason = process_game(game)
    assert reason is None
    assert row["WhitePostElo"] is None and row["BlackPostElo"] is None


def test_games_that_are_skipped():
    no_white = dict(GAME)
    del no_white["White"]
    assert process_game(no_white) == (None, "missing White")
    assert process_game({**GAME, "WhiteElo": "abc"}) == (None, "invalid rating")
    assert process_game({**GAME, "TimeControl": "15+0"}) == (None, "unsupported time control")
    assert process_game({**GAME, "UTCDate": "2026.13.01"}) == (None, "invalid timestamp")


def test_preprocess_writes_csv(tmp_path):
    no_diffs = {k: v for k, v in GAME.items() if "RatingDiff" not in k}
    games = [GAME, no_diffs, {**GAME, "Opening": "?"}, {**GAME, "TimeControl": "-"}]
    output = tmp_path / "games.csv"

    stats = preprocess(make_zst_file(tmp_path, games), output)

    assert stats["games_read"] == 4
    assert stats["games_written"] == 3
    assert stats["skipped"] == {"unsupported time control": 1}
    assert stats["missing_post_ratings"] == 1
    assert stats["unknown_openings"] == 1

    with open(output, newline="") as file:
        reader = csv.DictReader(file)
        rows = list(reader)
    assert reader.fieldnames == COLUMNS
    assert len(rows) == 3
    assert rows[0]["WhitePostElo"] == "1364"
    assert rows[1]["WhitePostElo"] == ""   # missing value is left empty
    assert rows[2]["Opening"] == "Unknown"


def test_empty_dataset(tmp_path):
    output = tmp_path / "games.csv"
    stats = preprocess(make_zst_file(tmp_path, []), output)
    assert stats["games_written"] == 0
    assert output.read_text().strip() == ",".join(COLUMNS)  # header row only


def test_missing_input_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        preprocess(tmp_path / "nope.pgn.zst", tmp_path / "out.csv")


def test_input_that_is_not_zstandard(tmp_path):
    path = tmp_path / "plain.pgn"
    path.write_text('[White "a"]\n')
    with pytest.raises(ValueError):
        preprocess(path, tmp_path / "out.csv")
