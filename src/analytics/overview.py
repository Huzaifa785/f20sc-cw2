# headline numbers about a dataset, shown on the overview page of the gui

from src.utils.validators import TIME_CONTROLS


def dataset_overview(games):
    players = set(games["White"]) | set(games["Black"])
    known_openings = games["Opening"].value_counts().drop("Unknown", errors="ignore")
    has_games = len(games) > 0

    return {
        "games": len(games),
        "players": len(players),
        "first_game": games["Timestamp"].min() if has_games else None,
        "last_game": games["Timestamp"].max() if has_games else None,
        "time_control_counts": games["TimeControl"].value_counts().reindex(TIME_CONTROLS, fill_value=0),
        "median_rating": games["GameRating"].median() if has_games else None,
        "top_opening": known_openings.index[0] if len(known_openings) else None,
    }
