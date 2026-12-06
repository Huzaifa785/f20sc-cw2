# headline numbers about a dataset, shown on the overview page of the gui

import pandas as pd

from src.utils.validators import TIME_CONTROLS


def dataset_overview(games):
    appearances = pd.concat([games["White"], games["Black"]]).value_counts()
    openings = games["Opening"].value_counts()
    known_openings = openings.drop("Unknown", errors="ignore")
    has_games = len(games) > 0

    return {
        "games": len(games),
        "players": len(appearances),
        "first_game": games["Timestamp"].min() if has_games else None,
        "last_game": games["Timestamp"].max() if has_games else None,
        "time_control_counts": games["TimeControl"].value_counts().reindex(TIME_CONTROLS, fill_value=0),
        "median_rating": games["GameRating"].median() if has_games else None,
        "rating_low": games["GameRating"].quantile(0.1) if has_games else None,
        "rating_high": games["GameRating"].quantile(0.9) if has_games else None,
        "one_game_players_percent": (appearances == 1).mean() * 100 if has_games else None,
        "top_opening": known_openings.index[0] if len(known_openings) else None,
        "top_opening_percent": known_openings.iloc[0] / len(games) * 100 if len(known_openings) else None,
        "unknown_openings": int(openings.get("Unknown", 0)),
        "missing_post_ratings": int((games["WhitePostElo"].isna() | games["BlackPostElo"].isna()).sum()),
    }
