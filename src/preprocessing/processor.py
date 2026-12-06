# Preprocessing: reads a Lichess .pgn.zst file one game at a time and
# writes the metadata we need for the analysis to a CSV file

import csv
import io
import os
import re
from datetime import datetime

import chess.pgn
import zstandard

# columns of the output csv (the analysis and gui rely on these names)
COLUMNS = ["White", "Black", "WhiteElo", "BlackElo", "WhitePostElo", "BlackPostElo",
           "GameRating", "Opening", "TimeControl", "Timestamp"]

# a game without one of these headers is skipped
# (rating diffs and opening are optional, see process_game)
REQUIRED_HEADERS = ["White", "Black", "WhiteElo", "BlackElo", "TimeControl", "UTCDate", "UTCTime"]


def open_pgn_file(path):
    # returns a text stream that decompresses while reading, so the file is never fully in memory
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Input file not found: {path}")

    # every zstandard file starts with these 4 bytes
    with open(path, "rb") as file:
        if file.read(4) != b"\x28\xb5\x2f\xfd":
            raise ValueError(f"Input file is not a Zstandard (.zst) file: {path}")

    reader = zstandard.ZstdDecompressor().stream_reader(open(path, "rb"), closefd=True)
    return io.TextIOWrapper(reader, encoding="utf-8")


def to_int(value):
    # "1500" -> 1500, "+9" -> 9, None or "?" -> None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def get_post_rating(rating, rating_diff):
    if rating_diff is None:
        return None  # unknown, we don't guess it
    return rating + rating_diff


def get_game_rating(white_elo, black_elo):
    return (white_elo + black_elo) / 2


def get_main_opening(opening):
    # "Englund Gambit: Stockholm Variation" -> "Englund Gambit"
    if opening is None:
        return "Unknown"
    main_name = opening.split(":")[0].strip()
    if main_name in ("", "?"):
        return "Unknown"
    return main_name


def get_time_control_category(time_control):
    # "180+2" -> estimated duration 180 + 40*2 = 260 seconds -> "blitz"
    match = re.fullmatch(r"(\d+)\+(\d+)", time_control)
    if match is None:
        return None
    duration = int(match.group(1)) + 40 * int(match.group(2))

    if 30 <= duration < 180:
        return "bullet"
    if 180 <= duration < 480:
        return "blitz"
    if 480 <= duration < 1500:
        return "rapid"
    return None  # ultrabullet, classical etc. are not used


def get_timestamp(utc_date, utc_time):
    # "2026.08.01" + "00:00:01" -> "2026-08-01 00:00:01"
    try:
        moment = datetime.strptime(utc_date + " " + utc_time, "%Y.%m.%d %H:%M:%S")
    except ValueError:
        return None
    return moment.strftime("%Y-%m-%d %H:%M:%S")


def process_game(headers):
    # returns (row, None) for a usable game, or (None, reason) if it is skipped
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

    # games without rating diffs are kept, their post ratings are left empty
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


def stats_summary(stats):
    # the preprocessing statistics as text, used by both the cli and the gui
    lines = [
        f"Games read:    {stats['games_read']:,}",
        f"Games written: {stats['games_written']:,}",
        f"Games skipped: {sum(stats['skipped'].values()):,}",
    ]
    for reason, count in stats["skipped"].items():
        lines.append(f"    {reason}: {count:,}")
    lines.append(f"Kept with missing post-game ratings: {stats['missing_post_ratings']:,}")
    lines.append(f"Kept with unknown opening: {stats['unknown_openings']:,}")
    if stats["games_written"] == 0:
        lines.append("Warning: no usable games found, the CSV only has the header row.")
    return "\n".join(lines)


def preprocess(input_path, output_path):
    stats = {"games_read": 0, "games_written": 0, "skipped": {},
             "missing_post_ratings": 0, "unknown_openings": 0}

    with open_pgn_file(input_path) as pgn_file, open(output_path, "w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=COLUMNS)
        writer.writeheader()

        while True:
            # read_headers skips the moves, which makes it much faster than read_game
            headers = chess.pgn.read_headers(pgn_file)
            if headers is None:
                break
            stats["games_read"] += 1

            row, reason = process_game(headers)
            if row is None:
                stats["skipped"][reason] = stats["skipped"].get(reason, 0) + 1
                continue

            writer.writerow(row)  # None values are written as empty fields
            stats["games_written"] += 1
            if row["WhitePostElo"] is None or row["BlackPostElo"] is None:
                stats["missing_post_ratings"] += 1
            if row["Opening"] == "Unknown":
                stats["unknown_openings"] += 1

    return stats
