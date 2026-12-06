# loads the csv made by the preprocessing step and checks it is valid

import os

import pandas as pd

from src.preprocessing.processor import COLUMNS
from src.utils.validators import TIME_CONTROLS


def load_games(csv_path):
    if not os.path.isfile(csv_path):
        raise FileNotFoundError(f"Processed data file not found: {csv_path} (run the preprocessing step first)")

    try:
        games = pd.read_csv(
            csv_path,
            dtype={"WhiteElo": "Int64", "BlackElo": "Int64",
                   "WhitePostElo": "Int64", "BlackPostElo": "Int64", "GameRating": "float64"},
            keep_default_na=False,  # so usernames like "NA" are not turned into missing values
            na_values={"WhitePostElo": [""], "BlackPostElo": [""]},
        )
    except ValueError as error:  # also covers empty files and broken csv
        raise ValueError(f"Could not read {csv_path} as a processed games CSV: {error}") from error

    missing_columns = [column for column in COLUMNS if column not in games.columns]
    if missing_columns:
        raise ValueError(f"{csv_path} is missing columns: {', '.join(missing_columns)}")

    try:
        games["Timestamp"] = pd.to_datetime(games["Timestamp"], format="%Y-%m-%d %H:%M:%S")
    except ValueError as error:
        raise ValueError(f"{csv_path} has an invalid Timestamp (expected YYYY-MM-DD HH:MM:SS)") from error

    bad_time_controls = set(games["TimeControl"]) - set(TIME_CONTROLS)
    if bad_time_controls:
        raise ValueError(f"{csv_path} has unknown time controls: {', '.join(sorted(bad_time_controls))}")

    # the raw file is not in time order, so sort once here (stable keeps file order for equal times)
    return games.sort_values("Timestamp", kind="stable", ignore_index=True)
