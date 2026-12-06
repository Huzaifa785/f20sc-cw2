"""Tests for loading the processed CSV. Run with: python -m pytest tests/test_data_loader.py -v"""

import pytest

from src.utils.data_loader import load_games

HEADER = "White,Black,WhiteElo,BlackElo,WhitePostElo,BlackPostElo,GameRating,Opening,TimeControl,Timestamp\n"
GOOD_ROW = "alice,bob,1500,1600,1510,,1550.0,Sicilian Defense,blitz,2026-08-02 10:00:00\n"
EARLIER_ROW = "NA,carol,1400,1400,1405,1395,1400.0,French Defense,rapid,2026-08-01 09:00:00\n"


def write_csv(tmp_path, text):
    path = tmp_path / "games.csv"
    path.write_text(text)
    return path


def test_loads_and_sorts_by_time(tmp_path):
    games = load_games(write_csv(tmp_path, HEADER + GOOD_ROW + EARLIER_ROW))
    assert list(games["White"]) == ["NA", "alice"]  # sorted by Timestamp; "NA" stays a name
    assert games["BlackPostElo"].isna().tolist() == [False, True]


def test_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_games(tmp_path / "nope.csv")


@pytest.mark.parametrize("text", [
    "",                                                  # empty file
    "a,b,c\n1,2,3\n",                                    # not our CSV
    HEADER + GOOD_ROW.replace("1500,1600", "abc,1600"),  # bad rating
    HEADER + GOOD_ROW.replace("1550.0", "oops"),         # bad game rating
    HEADER + GOOD_ROW.replace("blitz", "classical"),     # unknown time control
    HEADER + GOOD_ROW.replace("2026-08-02 10:00:00", "yesterday"),  # bad timestamp
])
def test_malformed_files_are_rejected(tmp_path, text):
    with pytest.raises(ValueError):
        load_games(write_csv(tmp_path, text))
