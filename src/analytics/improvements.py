"""
B. Top 10 most improved players.

Improvement = last post-game rating - first pre-game rating,
looking only at games of one time control (Lichess keeps a separate
rating for bullet, blitz and rapid).
"""

import pandas as pd

from src.utils.validators import check_time_control


def player_games(games):
    """Turn each game into two rows, one per player, so we can follow a
    player whether they played White or Black.

    Columns: Player, PreRating, PostRating, Timestamp, GameOrder.
    """
    white = pd.DataFrame({
        "Player": games["White"],
        "PreRating": games["WhiteElo"],
        "PostRating": games["WhitePostElo"],
        "Timestamp": games["Timestamp"],
        "GameOrder": games.index,
    })
    black = pd.DataFrame({
        "Player": games["Black"],
        "PreRating": games["BlackElo"],
        "PostRating": games["BlackPostElo"],
        "Timestamp": games["Timestamp"],
        "GameOrder": games.index,
    })
    both = pd.concat([white, black], ignore_index=True)
    # GameOrder breaks ties between games with the same timestamp
    return both.sort_values(["Timestamp", "GameOrder"], kind="stable", ignore_index=True)


def most_improved_players(games, time_control, top_n=10):
    """Return the top_n players with the biggest rating improvement in one time control.

    Columns: Player, InitialRating, FinalRating, Improvement, GamesPlayed.

    - InitialRating is the pre-game rating of the player's first game.
    - FinalRating is the post-game rating of the player's last game. A few
      games have no post-game rating (see README); for those players we use
      the last game that has one, instead of guessing a value.
    - Ties are ordered by player name so the result is always the same.
    """
    check_time_control(time_control)
    if top_n < 1:
        raise ValueError("top_n must be at least 1")

    selected = games[games["TimeControl"] == time_control]
    appearances = player_games(selected)

    # groupby "first" and "last" skip missing values, so FinalRating is the
    # last known post-game rating.
    players = appearances.groupby("Player").agg(
        InitialRating=("PreRating", "first"),
        FinalRating=("PostRating", "last"),
        GamesPlayed=("PreRating", "size"),
    ).reset_index()

    # Players whose post-game rating is never known cannot be measured
    players = players.dropna(subset=["FinalRating"])

    players["Improvement"] = players["FinalRating"] - players["InitialRating"]
    players = players.sort_values(["Improvement", "Player"], ascending=[False, True])
    columns = ["Player", "InitialRating", "FinalRating", "Improvement", "GamesPlayed"]
    return players[columns].head(top_n).reset_index(drop=True)
