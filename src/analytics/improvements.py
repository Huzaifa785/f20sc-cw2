# B. top 10 most improved players
# improvement = post-game rating of the last game - pre-game rating of the first game,
# within one time control (lichess has a separate rating for bullet, blitz and rapid)

import pandas as pd

from src.utils.validators import check_time_control


def player_games(games):
    # one row per player per game, so a player can be followed as white and as black
    white = pd.DataFrame({"Player": games["White"], "PreRating": games["WhiteElo"],
                          "PostRating": games["WhitePostElo"], "Timestamp": games["Timestamp"],
                          "GameOrder": games.index})
    black = pd.DataFrame({"Player": games["Black"], "PreRating": games["BlackElo"],
                          "PostRating": games["BlackPostElo"], "Timestamp": games["Timestamp"],
                          "GameOrder": games.index})
    both = pd.concat([white, black], ignore_index=True)
    # GameOrder breaks ties between games with the same timestamp
    return both.sort_values(["Timestamp", "GameOrder"], kind="stable", ignore_index=True)


def most_improved_players(games, time_control, top_n=10):
    check_time_control(time_control)
    if top_n < 1:
        raise ValueError("top_n must be at least 1")

    appearances = player_games(games[games["TimeControl"] == time_control])

    # "first" and "last" skip missing values, so if the last game has no post rating
    # we use the last one that is known instead of guessing
    players = appearances.groupby("Player").agg(
        InitialRating=("PreRating", "first"),
        FinalRating=("PostRating", "last"),
        GamesPlayed=("PreRating", "size"),
    ).reset_index()
    players = players.dropna(subset=["FinalRating"])  # no known post rating at all

    players["Improvement"] = players["FinalRating"] - players["InitialRating"]
    players = players.sort_values(["Improvement", "Player"], ascending=[False, True])  # ties by name
    columns = ["Player", "InitialRating", "FinalRating", "Improvement", "GamesPlayed"]
    return players[columns].head(top_n).reset_index(drop=True)
