"""
Preprocessing for the F20SC CW2 chess analytics project.

Reads a Lichess PGN file compressed with Zstandard (.pgn.zst) one game at a
time and writes one CSV row per usable game. The CSV is the shared input for
the analytics and GUI parts of the project, so its columns must not change
without agreement from the whole group.

Main entry point: preprocess(raw_path, output_path)
"""

import csv
import io
import os
import re
from collections import Counter
from datetime import datetime

import chess.pgn
import zstandard


# Column order of the processed CSV (the "integration contract" with teammates).
OUTPUT_COLUMNS = [
    "White",
    "Black",
    "WhiteElo",
    "BlackElo",
    "WhitePostElo",
    "BlackPostElo",
    "GameRating",
    "Opening",
    "TimeControl",
    "Timestamp",
]

# Headers a game must have to be kept. The rating differences are NOT in this
# list: a game without them is kept and its post-game ratings are left empty.
# A missing Opening is also allowed and becomes "Unknown".
REQUIRED_HEADERS = ["White", "Black", "WhiteElo", "BlackElo", "TimeControl", "UTCDate", "UTCTime"]

# Values Lichess (and PGN in general) uses to mean "no data".
PLACEHOLDER_VALUES = {"", "?", "-"}

UNKNOWN_OPENING = "Unknown"

# Every Zstandard file starts with these four bytes.
ZSTD_MAGIC_NUMBER = b"\x28\xb5\x2f\xfd"

# Estimated duration (seconds) ranges for each category: lower <= d < upper.
TIME_CONTROL_CATEGORIES = [
    ("bullet", 30, 180),
    ("blitz", 180, 480),
    ("rapid", 480, 1500),
]

TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"


class PreprocessingError(Exception):
    """Raised when preprocessing cannot continue (bad input file, unwritable output, ...)."""


# --------------------------------------------------------------------------
# Opening the compressed input
# --------------------------------------------------------------------------

def open_pgn_stream(raw_path):
    """Check the input file and return a text stream that decompresses it as it is read.

    The caller must close the returned stream (use it in a `with` block).
    Raises PreprocessingError if the file is missing, unreadable, empty,
    not Zstandard, corrupt or truncated.
    """
    if not os.path.exists(raw_path):
        raise PreprocessingError(f"Input file not found: {raw_path}")
    if not os.path.isfile(raw_path):
        raise PreprocessingError(f"Input path is not a file: {raw_path}")

    try:
        # Check the magic number so we can give a clear message for wrong file types.
        with open(raw_path, "rb") as check_file:
            first_bytes = check_file.read(4)
        if len(first_bytes) == 0:
            raise PreprocessingError(f"Input file is empty: {raw_path}")
        if first_bytes != ZSTD_MAGIC_NUMBER:
            raise PreprocessingError(f"Input file is not a Zstandard (.zst) file: {raw_path}")

        # stream_reader (used below) silently stops at the end of a truncated
        # file instead of raising an error, so check the file is complete first.
        if not zstandard_file_is_complete(raw_path):
            raise PreprocessingError(f"Input file is truncated (incomplete download?): {raw_path}")

        compressed_file = open(raw_path, "rb")
    except zstandard.ZstdError as error:
        raise PreprocessingError(f"Input file is corrupt: {error}") from error
    except OSError as error:
        raise PreprocessingError(f"Cannot read input file {raw_path}: {error}") from error

    # stream_reader decompresses in small chunks, so the whole file is never in memory.
    # closefd=True means closing the text stream also closes the underlying file.
    binary_stream = zstandard.ZstdDecompressor().stream_reader(compressed_file, closefd=True)
    return io.TextIOWrapper(binary_stream, encoding="utf-8")


def zstandard_file_is_complete(raw_path, chunk_size=64 * 1024):
    """Return True if every Zstandard frame in the file ends properly.

    A .zst file is made of one or more "frames". We decompress the file chunk
    by chunk and throw the output away (so memory use stays small - with 1 MB
    chunks we measured ~360 MB peak memory, with 64 KB chunks ~20 MB); a
    decompressor's `eof` becomes True when it reaches the end of its frame.
    If the file ends while a frame is still unfinished, the file is truncated.
    Raises zstandard.ZstdError if the data is corrupt.
    """
    decompressor = None  # None means "not inside a frame"
    with open(raw_path, "rb") as compressed_file:
        while True:
            chunk = compressed_file.read(chunk_size)
            if not chunk:
                break
            while chunk:
                if decompressor is None:
                    decompressor = zstandard.ZstdDecompressor().decompressobj()
                decompressor.decompress(chunk)
                if decompressor.eof:
                    # Frame finished; any bytes after it belong to the next frame.
                    chunk = decompressor.unused_data
                    decompressor = None
                else:
                    chunk = b""
    return decompressor is None


# --------------------------------------------------------------------------
# Small helpers for individual header values
# --------------------------------------------------------------------------

def parse_rating(value):
    """Convert a rating or rating difference such as '1500', '+9' or '-8' to an int.

    Returns None for missing or malformed values (e.g. None, '?', '15OO', '9.5').
    A regex is used instead of plain int() because int() also accepts things
    like '1_500' or ' 15 ', which are not valid PGN ratings.
    """
    if value is None:
        return None
    value = value.strip()
    if not re.fullmatch(r"[+-]?\d+", value):
        return None
    return int(value)


def calculate_post_rating(pre_game_rating, rating_difference):
    """Post-game rating = pre-game rating + rating difference.

    Returns None if the difference is unknown, so we never invent a rating.
    """
    if pre_game_rating is None or rating_difference is None:
        return None
    return pre_game_rating + rating_difference


def calculate_game_rating(white_elo, black_elo):
    """Game rating = average of both pre-game ratings (can end in .5, so it is a float)."""
    return (white_elo + black_elo) / 2


def extract_main_opening(opening):
    """Return the main opening name: the text before the first colon.

    'Englund Gambit: Stockholm Variation' -> 'Englund Gambit'
    A missing or placeholder opening (e.g. '?') becomes 'Unknown'.
    """
    if opening is None:
        return UNKNOWN_OPENING
    main_name = opening.split(":", 1)[0].strip()
    if main_name in PLACEHOLDER_VALUES:
        return UNKNOWN_OPENING
    return main_name


def estimate_duration(time_control):
    """Estimated game duration in seconds: initial time + 40 * increment.

    '180+2' -> 260. Returns None for values that are not 'number+number' (e.g. '-').
    """
    if time_control is None:
        return None
    match = re.fullmatch(r"(\d+)\+(\d+)", time_control.strip())
    if match is None:
        return None
    initial_seconds = int(match.group(1))
    increment_seconds = int(match.group(2))
    return initial_seconds + 40 * increment_seconds


def classify_time_control(time_control):
    """Return 'bullet', 'blitz' or 'rapid', or None for anything else
    (unparsable, UltraBullet below 30 s, Classical/Correspondence at 1500 s or more)."""
    duration = estimate_duration(time_control)
    if duration is None:
        return None
    for category, lower_bound, upper_bound in TIME_CONTROL_CATEGORIES:
        if lower_bound <= duration < upper_bound:
            return category
    return None


def combine_timestamp(utc_date, utc_time):
    """Combine '2026.08.01' and '00:00:01' into '2026-08-01 00:00:01' (UTC).

    The values are only reformatted, never shifted, so the original time is kept exactly.
    Returns None if either part is missing or is not a real date/time.
    """
    if utc_date is None or utc_time is None:
        return None
    try:
        moment = datetime.strptime(f"{utc_date.strip()} {utc_time.strip()}", "%Y.%m.%d %H:%M:%S")
    except ValueError:
        return None
    return moment.strftime(TIMESTAMP_FORMAT)


# --------------------------------------------------------------------------
# One game -> one CSV row
# --------------------------------------------------------------------------

def process_game_headers(headers):
    """Turn the headers of one game into an output row.

    Returns (row, None) for a usable game, or (None, skip_reason) for a game
    that cannot be processed safely. `headers` can be any dict-like object,
    e.g. python-chess Headers or a plain dict (useful in tests).
    """
    for header_name in REQUIRED_HEADERS:
        value = headers.get(header_name)
        if value is None or value.strip() in PLACEHOLDER_VALUES:
            return None, f"missing {header_name}"

    white_elo = parse_rating(headers.get("WhiteElo"))
    black_elo = parse_rating(headers.get("BlackElo"))
    if white_elo is None or white_elo <= 0:
        return None, "invalid WhiteElo"
    if black_elo is None or black_elo <= 0:
        return None, "invalid BlackElo"

    time_control = headers.get("TimeControl")
    category = classify_time_control(time_control)
    if category is None:
        if estimate_duration(time_control) is None:
            return None, "invalid time control"
        return None, "time control not bullet/blitz/rapid"

    timestamp = combine_timestamp(headers.get("UTCDate"), headers.get("UTCTime"))
    if timestamp is None:
        return None, "invalid timestamp"

    # Rating differences are optional: a missing or malformed one gives an
    # empty post-game rating instead of a made-up number.
    white_diff = parse_rating(headers.get("WhiteRatingDiff"))
    black_diff = parse_rating(headers.get("BlackRatingDiff"))

    row = {
        "White": headers.get("White").strip(),
        "Black": headers.get("Black").strip(),
        "WhiteElo": white_elo,
        "BlackElo": black_elo,
        "WhitePostElo": calculate_post_rating(white_elo, white_diff),
        "BlackPostElo": calculate_post_rating(black_elo, black_diff),
        "GameRating": calculate_game_rating(white_elo, black_elo),
        "Opening": extract_main_opening(headers.get("Opening")),
        "TimeControl": category,
        "Timestamp": timestamp,
    }
    return row, None


# --------------------------------------------------------------------------
# Whole file
# --------------------------------------------------------------------------

def new_statistics():
    """Return an empty statistics dictionary for one preprocessing run."""
    return {
        "games_read": 0,
        "games_written": 0,
        "skipped": Counter(),          # skip reason -> number of games
        "time_controls": Counter(),    # bullet / blitz / rapid -> rows written
        "missing_white_post_elo": 0,   # rows written with an empty WhitePostElo
        "missing_black_post_elo": 0,   # rows written with an empty BlackPostElo
        "unknown_openings": 0,         # rows written with Opening = "Unknown"
    }


def update_statistics(statistics, row):
    """Count the facts about one written row that teammates should know about."""
    statistics["games_written"] += 1
    statistics["time_controls"][row["TimeControl"]] += 1
    if row["WhitePostElo"] is None:
        statistics["missing_white_post_elo"] += 1
    if row["BlackPostElo"] is None:
        statistics["missing_black_post_elo"] += 1
    if row["Opening"] == UNKNOWN_OPENING:
        statistics["unknown_openings"] += 1


def preprocess(raw_path, output_path, progress_callback=None, progress_every=50_000):
    """Read every game from raw_path and write the processed CSV to output_path.

    Games are read and written one at a time, so memory use stays small no
    matter how big the input is. Rows are written in the same order as the
    input file (which is NOT strictly chronological - sort by Timestamp).

    progress_callback, if given, is called as progress_callback(games_read)
    every `progress_every` games (e.g. to update a GUI or print progress).

    Returns the statistics dictionary (see new_statistics).
    Raises PreprocessingError if the input cannot be read or the output cannot
    be written. In that case any partly written output file is removed.
    """
    statistics = new_statistics()

    # Open the input first, so a bad input never creates an empty output file.
    pgn_stream = open_pgn_stream(raw_path)

    # Open the output separately: if this fails we must not delete anything,
    # because the file (if it exists) was not created by us.
    try:
        output_file = open(output_path, "w", newline="", encoding="utf-8")
    except OSError as error:
        pgn_stream.close()
        raise PreprocessingError(f"Cannot create output file {output_path}: {error}") from error

    try:
        with pgn_stream, output_file:
            writer = csv.DictWriter(output_file, fieldnames=OUTPUT_COLUMNS)
            writer.writeheader()

            while True:
                # read_headers reads one game's headers and skips its moves,
                # which is much faster than parsing every move with read_game.
                headers = chess.pgn.read_headers(pgn_stream)
                if headers is None:  # end of file
                    break
                statistics["games_read"] += 1

                row, skip_reason = process_game_headers(headers)
                if row is None:
                    statistics["skipped"][skip_reason] += 1
                else:
                    # csv writes None as an empty field, which pandas reads as missing.
                    writer.writerow(row)
                    update_statistics(statistics, row)

                if progress_callback and statistics["games_read"] % progress_every == 0:
                    progress_callback(statistics["games_read"])

    except zstandard.ZstdError as error:
        remove_partial_output(output_path)
        raise PreprocessingError(f"Input file is corrupt or truncated: {error}") from error
    except UnicodeDecodeError as error:
        remove_partial_output(output_path)
        raise PreprocessingError(f"Input file is not valid UTF-8 PGN text: {error}") from error
    except OSError as error:
        remove_partial_output(output_path)
        raise PreprocessingError(f"Error while reading input or writing output: {error}") from error

    return statistics


def remove_partial_output(output_path):
    """Delete a half-written output file so nobody mistakes it for a complete one."""
    try:
        if os.path.isfile(output_path):
            os.remove(output_path)
    except OSError:
        pass  # nothing more we can do; the original error is still reported


def format_statistics(statistics):
    """Return the statistics as readable text for the command line or GUI."""
    games_read = statistics["games_read"]
    games_written = statistics["games_written"]
    games_skipped = sum(statistics["skipped"].values())

    lines = [f"Games read:    {games_read:,}"]
    if games_read > 0:
        lines.append(f"Games written: {games_written:,} ({games_written / games_read * 100:.2f}%)")
    else:
        lines.append(f"Games written: {games_written:,}")

    for category in ["bullet", "blitz", "rapid"]:
        lines.append(f"    {category:<8} {statistics['time_controls'][category]:,}")

    lines.append(f"Games skipped: {games_skipped:,}")
    for reason, count in statistics["skipped"].most_common():
        lines.append(f"    {reason:<38} {count:,}")

    lines.append("Kept with missing values:")
    lines.append(f"    empty WhitePostElo (no rating diff)    {statistics['missing_white_post_elo']:,}")
    lines.append(f"    empty BlackPostElo (no rating diff)    {statistics['missing_black_post_elo']:,}")
    lines.append(f"    Opening = '{UNKNOWN_OPENING}'                      {statistics['unknown_openings']:,}")
    return "\n".join(lines)
