"""Loads the processed CSV made by the preprocessing step (see README for the columns)."""

import os

import pandas as pd

from src.utils.validators import TIME_CONTROLS

COLUMNS = ["White", "Black", "WhiteElo", "BlackElo", "WhitePostElo", "BlackPostElo",
           "GameRating", "Opening", "TimeControl", "Timestamp"]


def load_games(csv_path):
    """Read the processed games CSV into a DataFrame, sorted by time.

    Raises FileNotFoundError if the file is missing and ValueError if it is
    not a processed games CSV.
    """
    if not os.path.isfile(csv_path):
        raise FileNotFoundError(f"Processed data file not found: {csv_path} "
                                "(run the preprocessing step first)")

    try:
        games = pd.read_csv(
            csv_path,
            dtype={"WhiteElo": "Int64", "BlackElo": "Int64",
                   "WhitePostElo": "Int64", "BlackPostElo": "Int64", "GameRating": "float64"},
            keep_default_na=False,                                   # usernames like "NA" stay text
            na_values={"WhitePostElo": [""], "BlackPostElo": [""]},  # only these can be empty
        )
    except ValueError as error:  # also covers empty files and badly formed CSV
        raise ValueError(f"Could not read {csv_path} as a processed games CSV: {error}") from error

    missing_columns = [column for column in COLUMNS if column not in games.columns]
    if missing_columns:
        raise ValueError(f"{csv_path} is missing columns: {', '.join(missing_columns)}")

    # Check the values that the analyses rely on, so bad data is reported
    # here instead of giving wrong results later.
    try:
        games["Timestamp"] = pd.to_datetime(games["Timestamp"], format="%Y-%m-%d %H:%M:%S")
    except ValueError as error:
        raise ValueError(f"{csv_path} has an invalid Timestamp "
                         "(expected the format YYYY-MM-DD HH:MM:SS)") from error

    bad_time_controls = set(games["TimeControl"]) - set(TIME_CONTROLS)
    if bad_time_controls:
        raise ValueError(f"{csv_path} has unknown time controls: {', '.join(sorted(bad_time_controls))}")

    # The raw file is not in time order. A stable sort keeps the file order
    # for games with exactly the same timestamp.
    return games.sort_values("Timestamp", kind="stable", ignore_index=True)
