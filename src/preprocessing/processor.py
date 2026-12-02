"""
Preprocessing for F20SC CW2.

Reads a Lichess .pgn.zst file one game at a time and writes the useful
metadata of each game to a CSV file for the analytics and GUI.
"""

import csv
import io
import os
import re
from datetime import datetime

import chess.pgn
import zstandard

# Columns of the output CSV. The analytics and GUI rely on these names.
COLUMNS = ["White", "Black", "WhiteElo", "BlackElo", "WhitePostElo", "BlackPostElo",
           "GameRating", "Opening", "TimeControl", "Timestamp"]

# A game without one of these headers cannot be used.
# (The rating diffs and Opening are optional, see process_game.)
REQUIRED_HEADERS = ["White", "Black", "WhiteElo", "BlackElo", "TimeControl", "UTCDate", "UTCTime"]


def open_pgn_file(path):
    """Open a .pgn.zst file and return a text stream that decompresses while reading,
    so the whole file is never loaded into memory."""
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Input file not found: {path}")

    # Every Zstandard file starts with these 4 bytes
    with open(path, "rb") as file:
        if file.read(4) != b"\x28\xb5\x2f\xfd":
            raise ValueError(f"Input file is not a Zstandard (.zst) file: {path}")

    compressed_file = open(path, "rb")
    reader = zstandard.ZstdDecompressor().stream_reader(compressed_file, closefd=True)
    return io.TextIOWrapper(reader, encoding="utf-8")


def to_int(value):
    """'1500' -> 1500, '+9' -> 9, '-8' -> -8. Returns None if missing or not a number."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def get_post_rating(rating, rating_diff):
    """Post-game rating = pre-game rating + rating diff (None if the diff is unknown)."""
    if rating_diff is None:
        return None
    return rating + rating_diff


def get_game_rating(white_elo, black_elo):
    """Average of both players' pre-game ratings."""
    return (white_elo + black_elo) / 2


def get_main_opening(opening):
    """'Englund Gambit: Stockholm Variation' -> 'Englund Gambit'. Missing or '?' -> 'Unknown'."""
    if opening is None:
        return "Unknown"
    main_name = opening.split(":")[0].strip()
    if main_name in ("", "?"):
        return "Unknown"
    return main_name


def get_time_control_category(time_control):
    """Classify a time control like '180+2' as 'bullet', 'blitz' or 'rapid'.
    Returns None for anything else (e.g. '-', UltraBullet, Classical)."""
    match = re.fullmatch(r"(\d+)\+(\d+)", time_control)
    if match is None:
        return None

    initial_time = int(match.group(1))
    increment = int(match.group(2))
    duration = initial_time + 40 * increment  # estimated game length in seconds

    if 30 <= duration < 180:
        return "bullet"
    if 180 <= duration < 480:
        return "blitz"
    if 480 <= duration < 1500:
        return "rapid"
    return None


def get_timestamp(utc_date, utc_time):
    """'2026.08.01' + '00:00:01' -> '2026-08-01 00:00:01'. Returns None if invalid."""
    try:
        moment = datetime.strptime(utc_date + " " + utc_time, "%Y.%m.%d %H:%M:%S")
    except ValueError:
        return None
    return moment.strftime("%Y-%m-%d %H:%M:%S")


def process_game(headers):
    """Turn one game's headers into a CSV row.
    Returns (row, None) if the game is usable, otherwise (None, reason it was skipped)."""
    for name in REQUIRED_HEADERS:
        if headers.get(name, "").strip() in ("", "?"):
            return None, "missing " + name

    white_elo = to_int(headers["WhiteElo"])
    black_elo = to_int(headers["BlackElo"])
    if white_elo is None or black_elo is None:
        return None, "invalid rating"

    category = get_time_control_category(headers["TimeControl"])
    if category is None:
        return None, "unsupported time control"

    timestamp = get_timestamp(headers["UTCDate"], headers["UTCTime"])
    if timestamp is None:
        return None, "invalid timestamp"

    # Rating diffs can be missing. We keep the game but leave the post-game
    # ratings empty instead of making up a value.
    white_diff = to_int(headers.get("WhiteRatingDiff"))
    black_diff = to_int(headers.get("BlackRatingDiff"))

    row = {
        "White": headers["White"],
        "Black": headers["Black"],
        "WhiteElo": white_elo,
        "BlackElo": black_elo,
        "WhitePostElo": get_post_rating(white_elo, white_diff),
        "BlackPostElo": get_post_rating(black_elo, black_diff),
        "GameRating": get_game_rating(white_elo, black_elo),
        "Opening": get_main_opening(headers.get("Opening")),
        "TimeControl": category,
        "Timestamp": timestamp,
    }
    return row, None


def preprocess(input_path, output_path):
    """Read every game from input_path and write the usable ones to output_path.
    Games are handled one at a time, so memory use stays small.
    Returns a dictionary of statistics about the run."""
    stats = {
        "games_read": 0,
        "games_written": 0,
        "skipped": {},              # reason -> number of games
        "missing_post_ratings": 0,  # kept games with an empty WhitePostElo/BlackPostElo
        "unknown_openings": 0,      # kept games with Opening = "Unknown"
    }

    with open_pgn_file(input_path) as pgn_file, \
            open(output_path, "w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=COLUMNS)
        writer.writeheader()

        while True:
            # read_headers only reads the headers and skips the moves (much faster)
            headers = chess.pgn.read_headers(pgn_file)
            if headers is None:  # end of file
                break
            stats["games_read"] += 1

            row, reason = process_game(headers)
            if row is None:
                stats["skipped"][reason] = stats["skipped"].get(reason, 0) + 1
                continue

            writer.writerow(row)  # None is written as an empty field
            stats["games_written"] += 1
            if row["WhitePostElo"] is None or row["BlackPostElo"] is None:
                stats["missing_post_ratings"] += 1
            if row["Opening"] == "Unknown":
                stats["unknown_openings"] += 1

    return stats
