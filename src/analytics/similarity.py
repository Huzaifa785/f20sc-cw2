# C. player similarity
#
# a metric is a function metric(games, player) that returns a DataFrame indexed by the
# other players, with a "Distance" column (smaller = more similar), a "Games" column and
# any extra columns worth showing. most_similar_players takes the metric as an argument,
# so adding a new metric only needs a new function and an entry in METRICS

import numpy as np
import pandas as pd

from src.utils.validators import TIME_CONTROLS


def all_players(games):
    return sorted(set(games["White"]) | set(games["Black"]))


def check_player(games, player):
    if player in set(games["White"]) or player in set(games["Black"]):
        return
    # lichess names are not case sensitive, so suggest the right spelling if only the case is wrong
    matches = [name for name in all_players(games) if name.lower() == str(player).lower()]
    hint = f" Did you mean '{matches[0]}'?" if matches else ""
    raise ValueError(f"Player '{player}' does not appear in the data.{hint}")


def time_format_percentages(games):
    # % of bullet, blitz and rapid games for every player, plus their number of games
    as_white = games[["White", "TimeControl"]].rename(columns={"White": "Player"})
    as_black = games[["Black", "TimeControl"]].rename(columns={"Black": "Player"})
    appearances = pd.concat([as_white, as_black], ignore_index=True)

    counts = pd.crosstab(appearances["Player"], appearances["TimeControl"])
    counts = counts.reindex(columns=TIME_CONTROLS, fill_value=0).rename_axis(columns=None)
    percentages = counts.div(counts.sum(axis=1), axis=0) * 100
    percentages["Games"] = counts.sum(axis=1)
    return percentages


def time_format_distance(games, player):
    # metric 1: d = sqrt((x_bu - y_bu)^2 + (x_bl - y_bl)^2 + (x_ra - y_ra)^2)
    percentages = time_format_percentages(games)
    target = percentages.loc[player, TIME_CONTROLS]
    others = percentages.drop(index=player)
    result = others.round(1)
    result["Distance"] = np.sqrt(((others[TIME_CONTROLS] - target) ** 2).sum(axis=1))
    return result


def favourite_black_openings(games):
    # each player's most played opening as black and the % of their black games that used it
    counts = games.groupby(["Black", "Opening"]).size().reset_index(name="Games")
    black_games = counts.groupby("Black")["Games"].sum()

    # most played first, ties go to the alphabetically first opening
    counts = counts.sort_values(["Black", "Games", "Opening"], ascending=[True, False, True])
    favourites = counts.drop_duplicates("Black").set_index("Black")

    result = pd.DataFrame({"FavouriteOpening": favourites["Opening"], "Games": black_games})
    result["Percent"] = favourites["Games"] / black_games * 100
    result.index.name = "Player"
    return result


def black_opening_distance(games, player):
    # metric 2: only players with the same favourite opening as black are compared,
    # distance = difference between their favourite opening percentages
    favourites = favourite_black_openings(games)
    if player not in favourites.index:
        raise ValueError(f"Player '{player}' has not played any games as Black.")
    target = favourites.loc[player]

    others = favourites.drop(index=player)
    same_opening = others[others["FavouriteOpening"] == target["FavouriteOpening"]].copy()
    same_opening["Distance"] = (same_opening["Percent"] - target["Percent"]).abs()
    same_opening["Percent"] = same_opening["Percent"].round(1)
    return same_opening


METRICS = {
    "time-formats": time_format_distance,
    "black-openings": black_opening_distance,
}


def most_similar_players(games, player, metric, top_n=10):
    check_player(games, player)
    distances = metric(games, player).rename_axis("Player").reset_index()
    distances["Distance"] = distances["Distance"].round(2)

    # lots of players have the same distance (most only played a few games), so ties go to
    # the player with more games and then by name
    distances = distances.sort_values(["Distance", "Games", "Player"], ascending=[True, False, True])

    first = ["Player", "Distance", "Games"]
    columns = first + [column for column in distances.columns if column not in first]
    return distances[columns].head(top_n).reset_index(drop=True)
