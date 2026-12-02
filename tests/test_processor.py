"""Unit tests for src/preprocessing/processor.py.

Run from the project root:
    python -m pytest tests/test_processor.py -v
"""

import csv
import os

import pytest
import zstandard

from src.preprocessing import processor
from src.preprocessing.processor import (
    OUTPUT_COLUMNS,
    PreprocessingError,
    calculate_game_rating,
    calculate_post_rating,
    classify_time_control,
    combine_timestamp,
    estimate_duration,
    extract_main_opening,
    open_pgn_stream,
    parse_rating,
    preprocess,
    process_game_headers,
)


# --------------------------------------------------------------------------
# Test fixtures: small hand-written games and temporary .zst files
# --------------------------------------------------------------------------

# Headers of a normal, valid game (copied from the first game in small.pgn.zst).
VALID_HEADERS = {
    "Event": "Rated Bullet tournament https://lichess.org/tournament/summer26",
    "Site": "https://lichess.org/UGgzYL1g",
    "White": "DevaanshT",
    "Black": "chessithebest",
    "Result": "0-1",
    "UTCDate": "2026.08.01",
    "UTCTime": "00:00:01",
    "WhiteElo": "1372",
    "BlackElo": "1376",
    "WhiteRatingDiff": "-8",
    "BlackRatingDiff": "+9",
    "ECO": "B06",
    "Opening": "Modern Defense",
    "TimeControl": "60+0",
    "Termination": "Normal",
}


def make_headers(**changes):
    """Return a copy of VALID_HEADERS with some values changed.
    A value of None removes that header completely."""
    headers = dict(VALID_HEADERS)
    for name, value in changes.items():
        if value is None:
            headers.pop(name, None)
        else:
            headers[name] = value
    return headers


def make_pgn_game(**changes):
    """Return the PGN text of one game, using make_headers for its headers."""
    headers = make_headers(**changes)
    header_lines = "".join(f'[{name} "{value}"]\n' for name, value in headers.items())
    return header_lines + "\n1. e4 { [%clk 0:01:00] } 1... g6 { [%clk 0:01:00] } 0-1\n\n"


def write_zst(folder, pgn_text, file_name="games.pgn.zst"):
    """Compress pgn_text with Zstandard into a temporary file and return its path."""
    path = folder / file_name
    path.write_bytes(zstandard.ZstdCompressor().compress(pgn_text.encode("utf-8")))
    return path


def read_csv_rows(path):
    with open(path, newline="", encoding="utf-8") as csv_file:
        reader = csv.DictReader(csv_file)
        return reader.fieldnames, list(reader)


# --------------------------------------------------------------------------
# Ratings
# --------------------------------------------------------------------------

def test_parse_rating_accepts_plain_and_signed_numbers():
    assert parse_rating("1500") == 1500
    assert parse_rating("+9") == 9
    assert parse_rating("-8") == -8
    assert parse_rating(" 1500 ") == 1500


@pytest.mark.parametrize("bad_value", [None, "", "?", "15OO", "9.5", "1_500", "+", "12 34"])
def test_parse_rating_rejects_missing_or_malformed_values(bad_value):
    assert parse_rating(bad_value) is None


def test_post_rating_adds_positive_and_negative_differences():
    assert calculate_post_rating(1372, -8) == 1364
    assert calculate_post_rating(1376, 9) == 1385
    assert calculate_post_rating(1500, 0) == 1500


def test_post_rating_is_none_when_difference_is_unknown():
    # A missing rating difference must never be replaced by a guessed value.
    assert calculate_post_rating(1500, None) is None


def test_game_rating_is_average_of_pre_game_ratings():
    assert calculate_game_rating(1372, 1376) == 1374.0
    assert calculate_game_rating(1768, 1887) == 1827.5  # odd sum keeps the .5
    assert isinstance(calculate_game_rating(1500, 1500), float)


# --------------------------------------------------------------------------
# Openings
# --------------------------------------------------------------------------

@pytest.mark.parametrize("raw_opening, expected", [
    ("Englund Gambit: Stockholm Variation", "Englund Gambit"),
    ("Modern Defense", "Modern Defense"),
    ("Sicilian Defense: Najdorf Variation, English Attack", "Sicilian Defense"),
    ("A: B: C", "A"),                                         # only the first colon matters
    ("London System, with Bd3", "London System, with Bd3"),   # agreed: comma is kept
    ("  French Defense : Knight Variation", "French Defense"),
])
def test_extract_main_opening(raw_opening, expected):
    assert extract_main_opening(raw_opening) == expected


@pytest.mark.parametrize("raw_opening", ["?", "", "   ", None, ": Some Variation"])
def test_missing_or_unknown_opening_becomes_unknown(raw_opening):
    assert extract_main_opening(raw_opening) == "Unknown"


# --------------------------------------------------------------------------
# Time controls
# --------------------------------------------------------------------------

def test_estimate_duration_uses_forty_moves_of_increment():
    assert estimate_duration("60+0") == 60
    assert estimate_duration("180+2") == 260
    assert estimate_duration("0+1") == 40


@pytest.mark.parametrize("time_control, expected", [
    ("30+0", "bullet"), ("60+0", "bullet"), ("120+1", "bullet"), ("0+1", "bullet"), ("179+0", "bullet"),
    ("180+0", "blitz"), ("180+2", "blitz"), ("300+3", "blitz"), ("479+0", "blitz"),
    ("480+0", "rapid"), ("600+5", "rapid"), ("900+10", "rapid"), ("1499+0", "rapid"),
])
def test_classify_bullet_blitz_rapid_including_boundaries(time_control, expected):
    assert classify_time_control(time_control) == expected


@pytest.mark.parametrize("time_control", [
    "15+0", "29+0",               # UltraBullet: shorter than 30 s
    "1500+0", "1800+0", "900+15",  # Classical: 1500 s or longer
])
def test_time_controls_outside_categories_are_not_classified(time_control):
    assert classify_time_control(time_control) is None


@pytest.mark.parametrize("time_control", ["-", "?", "", None, "abc", "180", "180+", "1/259200", "-60+0"])
def test_malformed_time_controls_are_rejected(time_control):
    assert estimate_duration(time_control) is None
    assert classify_time_control(time_control) is None


# --------------------------------------------------------------------------
# Timestamps
# --------------------------------------------------------------------------

def test_combine_timestamp_keeps_exact_time():
    assert combine_timestamp("2026.08.01", "00:00:01") == "2026-08-01 00:00:01"
    assert combine_timestamp("2026.08.19", "23:59:59") == "2026-08-19 23:59:59"


def test_timestamps_sort_chronologically_as_text():
    earlier = combine_timestamp("2026.08.01", "23:59:59")
    later = combine_timestamp("2026.08.02", "00:00:00")
    assert earlier < later


@pytest.mark.parametrize("utc_date, utc_time", [
    ("????.??.??", "00:00:01"),
    ("2026.02.30", "12:00:00"),   # no 30th of February
    ("2026.08.01", "24:00:00"),
    ("2026-08-01", "00:00:01"),   # wrong separator
    (None, "00:00:01"),
    ("2026.08.01", None),
])
def test_invalid_timestamps_return_none(utc_date, utc_time):
    assert combine_timestamp(utc_date, utc_time) is None


# --------------------------------------------------------------------------
# One game -> one row
# --------------------------------------------------------------------------

def test_valid_game_produces_expected_row():
    row, reason = process_game_headers(make_headers())
    assert reason is None
    assert row == {
        "White": "DevaanshT",
        "Black": "chessithebest",
        "WhiteElo": 1372,
        "BlackElo": 1376,
        "WhitePostElo": 1364,
        "BlackPostElo": 1385,
        "GameRating": 1374.0,
        "Opening": "Modern Defense",
        "TimeControl": "bullet",
        "Timestamp": "2026-08-01 00:00:01",
    }
    assert list(row.keys()) == OUTPUT_COLUMNS


def test_game_without_rating_differences_is_kept_with_empty_post_ratings():
    row, reason = process_game_headers(make_headers(WhiteRatingDiff=None, BlackRatingDiff=None))
    assert reason is None
    assert row["WhitePostElo"] is None
    assert row["BlackPostElo"] is None
    assert row["WhiteElo"] == 1372  # the rest of the row is still filled in
    assert row["GameRating"] == 1374.0


def test_only_the_side_with_a_bad_difference_is_left_empty():
    row, reason = process_game_headers(make_headers(BlackRatingDiff="abc"))
    assert reason is None
    assert row["WhitePostElo"] == 1364
    assert row["BlackPostElo"] is None


def test_unknown_opening_is_kept_as_unknown():
    row, _ = process_game_headers(make_headers(Opening="?"))
    assert row["Opening"] == "Unknown"
    row, _ = process_game_headers(make_headers(Opening=None))
    assert row["Opening"] == "Unknown"


@pytest.mark.parametrize("header_name", ["White", "Black", "WhiteElo", "BlackElo",
                                         "TimeControl", "UTCDate", "UTCTime"])
def test_missing_required_header_skips_game(header_name):
    row, reason = process_game_headers(make_headers(**{header_name: None}))
    assert row is None
    assert reason == f"missing {header_name}"


def test_placeholder_player_name_skips_game():
    row, reason = process_game_headers(make_headers(White="?"))
    assert row is None
    assert reason == "missing White"


@pytest.mark.parametrize("changes, expected_reason", [
    ({"WhiteElo": "abc"}, "invalid WhiteElo"),
    ({"BlackElo": "15.5"}, "invalid BlackElo"),
    ({"WhiteElo": "0"}, "invalid WhiteElo"),
    ({"BlackElo": "-1500"}, "invalid BlackElo"),
    ({"TimeControl": "-"}, "missing TimeControl"),
    ({"TimeControl": "1/259200"}, "invalid time control"),
    ({"TimeControl": "15+0"}, "time control not bullet/blitz/rapid"),
    ({"TimeControl": "1800+0"}, "time control not bullet/blitz/rapid"),
    ({"UTCDate": "2026.13.01"}, "invalid timestamp"),
    ({"UTCTime": "99:00:00"}, "invalid timestamp"),
])
def test_invalid_values_skip_game_with_reason(changes, expected_reason):
    row, reason = process_game_headers(make_headers(**changes))
    assert row is None
    assert reason == expected_reason


# --------------------------------------------------------------------------
# Reading compressed PGN
# --------------------------------------------------------------------------

def test_open_pgn_stream_reads_compressed_text(tmp_path):
    path = write_zst(tmp_path, make_pgn_game())
    with open_pgn_stream(path) as stream:
        first_line = stream.readline()
    assert first_line.startswith("[Event ")


def test_missing_input_file_raises_error(tmp_path):
    with pytest.raises(PreprocessingError, match="not found"):
        open_pgn_stream(tmp_path / "does_not_exist.pgn.zst")


def test_directory_as_input_raises_error(tmp_path):
    with pytest.raises(PreprocessingError, match="not a file"):
        open_pgn_stream(tmp_path)


def test_empty_input_file_raises_error(tmp_path):
    path = tmp_path / "empty.pgn.zst"
    path.write_bytes(b"")
    with pytest.raises(PreprocessingError, match="empty"):
        open_pgn_stream(path)


def test_uncompressed_pgn_raises_error(tmp_path):
    path = tmp_path / "plain.pgn.zst"
    path.write_text(make_pgn_game())
    with pytest.raises(PreprocessingError, match="not a Zstandard"):
        open_pgn_stream(path)


def test_truncated_zstandard_file_raises_error(tmp_path):
    compressed = zstandard.ZstdCompressor().compress((make_pgn_game() * 200).encode())
    path = tmp_path / "truncated.pgn.zst"
    path.write_bytes(compressed[: len(compressed) // 2])
    with pytest.raises(PreprocessingError, match="truncated"):
        open_pgn_stream(path)


def test_corrupt_zstandard_file_raises_error(tmp_path):
    # Like small.pgn.zst, the test file stores a checksum, so damaged data is detected
    # even when it still happens to decompress into something.
    compressor = zstandard.ZstdCompressor(write_checksum=True)
    compressed = bytearray(compressor.compress((make_pgn_game() * 200).encode()))
    middle = len(compressed) // 2
    compressed[middle:middle + 20] = b"\x00" * 20
    path = tmp_path / "corrupt.pgn.zst"
    path.write_bytes(bytes(compressed))
    with pytest.raises(PreprocessingError):
        open_pgn_stream(path)


def test_file_with_several_zstandard_frames_is_read_completely(tmp_path):
    compressor = zstandard.ZstdCompressor()
    data = compressor.compress(make_pgn_game().encode()) + compressor.compress(
        make_pgn_game(White="SecondFramePlayer").encode())
    path = tmp_path / "two_frames.pgn.zst"
    path.write_bytes(data)

    output_path = tmp_path / "out.csv"
    statistics = preprocess(path, output_path)
    _, rows = read_csv_rows(output_path)
    assert statistics["games_written"] == 2
    assert rows[1]["White"] == "SecondFramePlayer"


# --------------------------------------------------------------------------
# Whole-file preprocessing and CSV output
# --------------------------------------------------------------------------

def test_preprocess_writes_expected_csv_and_statistics(tmp_path):
    pgn_text = (
        make_pgn_game()                                                    # kept
        + make_pgn_game(White="NoDiffs", WhiteRatingDiff=None, BlackRatingDiff=None)  # kept, empty post
        + make_pgn_game(White="NoOpening", Opening="?")                   # kept, Unknown
        + make_pgn_game(White="Blitzer", TimeControl="180+2")             # kept, blitz
        + make_pgn_game(TimeControl="15+0")                               # skipped
        + make_pgn_game(TimeControl="-")                                  # skipped
        + make_pgn_game(WhiteElo="?")                                     # skipped
    )
    raw_path = write_zst(tmp_path, pgn_text)
    output_path = tmp_path / "games.csv"

    statistics = preprocess(raw_path, output_path)

    assert statistics["games_read"] == 7
    assert statistics["games_written"] == 4
    assert statistics["skipped"] == {
        "time control not bullet/blitz/rapid": 1,
        "missing TimeControl": 1,
        "missing WhiteElo": 1,
    }
    assert statistics["time_controls"] == {"bullet": 3, "blitz": 1}
    assert statistics["missing_white_post_elo"] == 1
    assert statistics["missing_black_post_elo"] == 1
    assert statistics["unknown_openings"] == 1

    columns, rows = read_csv_rows(output_path)
    assert columns == OUTPUT_COLUMNS
    assert len(rows) == 4
    assert rows[0] == {
        "White": "DevaanshT", "Black": "chessithebest",
        "WhiteElo": "1372", "BlackElo": "1376",
        "WhitePostElo": "1364", "BlackPostElo": "1385",
        "GameRating": "1374.0", "Opening": "Modern Defense",
        "TimeControl": "bullet", "Timestamp": "2026-08-01 00:00:01",
    }
    # Missing post-game ratings are written as empty fields, not as 0 or a guess.
    assert rows[1]["White"] == "NoDiffs"
    assert rows[1]["WhitePostElo"] == ""
    assert rows[1]["BlackPostElo"] == ""
    assert rows[2]["Opening"] == "Unknown"
    assert rows[3]["TimeControl"] == "blitz"


def test_csv_loads_into_pandas_with_agreed_types(tmp_path):
    pandas = pytest.importorskip("pandas")
    # "NA" is a possible username; pandas would normally turn it into a missing value.
    pgn_text = make_pgn_game() + make_pgn_game(White="NA", WhiteRatingDiff=None, BlackRatingDiff=None)
    raw_path = write_zst(tmp_path, pgn_text)
    output_path = tmp_path / "games.csv"
    preprocess(raw_path, output_path)

    # This is the loading code recommended to teammates in the README.
    games = pandas.read_csv(
        output_path,
        dtype={"WhiteElo": "Int64", "BlackElo": "Int64",
               "WhitePostElo": "Int64", "BlackPostElo": "Int64", "GameRating": "float64"},
        parse_dates=["Timestamp"],
        keep_default_na=False,
        na_values={"WhitePostElo": [""], "BlackPostElo": [""]},
    )
    assert list(games.columns) == OUTPUT_COLUMNS
    assert games["White"].tolist() == ["DevaanshT", "NA"]
    assert str(games["WhitePostElo"].dtype) == "Int64"
    assert games["WhitePostElo"].isna().tolist() == [False, True]
    assert games["WhitePostElo"].iloc[0] == 1364
    assert pandas.api.types.is_datetime64_any_dtype(games["Timestamp"])


def test_dataset_with_no_games_writes_header_only(tmp_path):
    raw_path = write_zst(tmp_path, "")  # a valid .zst file containing no text
    output_path = tmp_path / "games.csv"

    statistics = preprocess(raw_path, output_path)

    assert statistics["games_read"] == 0
    assert statistics["games_written"] == 0
    columns, rows = read_csv_rows(output_path)
    assert columns == OUTPUT_COLUMNS
    assert rows == []


def test_dataset_with_only_unusable_games_writes_header_only(tmp_path):
    raw_path = write_zst(tmp_path, make_pgn_game(TimeControl="-") + "this is not a PGN game\n\n")
    output_path = tmp_path / "games.csv"

    statistics = preprocess(raw_path, output_path)

    assert statistics["games_read"] == 2
    assert statistics["games_written"] == 0
    assert statistics["skipped"]["missing White"] == 1  # the garbage text
    _, rows = read_csv_rows(output_path)
    assert rows == []


def test_preprocess_reports_progress(tmp_path):
    raw_path = write_zst(tmp_path, make_pgn_game() * 5)
    progress_values = []
    preprocess(raw_path, tmp_path / "games.csv", progress_callback=progress_values.append, progress_every=2)
    assert progress_values == [2, 4]


def test_unwritable_output_raises_error_and_creates_nothing(tmp_path):
    raw_path = write_zst(tmp_path, make_pgn_game())
    output_path = tmp_path / "missing_folder" / "games.csv"
    with pytest.raises(PreprocessingError, match="Cannot create output file"):
        preprocess(raw_path, output_path)
    assert not output_path.exists()


def test_bad_input_does_not_create_or_overwrite_output(tmp_path):
    output_path = tmp_path / "games.csv"
    output_path.write_text("previous results")
    with pytest.raises(PreprocessingError):
        preprocess(tmp_path / "missing.pgn.zst", output_path)
    assert output_path.read_text() == "previous results"


def test_partial_output_is_removed_when_input_fails_midway(tmp_path, monkeypatch):
    raw_path = write_zst(tmp_path, make_pgn_game() * 3)
    output_path = tmp_path / "games.csv"

    # Simulate the input stream failing after the first game has been read.
    real_read_headers = processor.chess.pgn.read_headers
    calls = {"count": 0}

    def failing_read_headers(stream):
        calls["count"] += 1
        if calls["count"] == 2:
            raise zstandard.ZstdError("simulated failure")
        return real_read_headers(stream)

    monkeypatch.setattr(processor.chess.pgn, "read_headers", failing_read_headers)

    with pytest.raises(PreprocessingError, match="corrupt or truncated"):
        preprocess(raw_path, output_path)
    assert not os.path.exists(output_path)


# --------------------------------------------------------------------------
# Command-line integration (only the preprocessing part of cw2.py)
# --------------------------------------------------------------------------

def test_cli_preprocesses_file(tmp_path, capsys):
    import cw2

    raw_path = write_zst(tmp_path, make_pgn_game())
    output_path = tmp_path / "games.csv"
    exit_code = cw2.main([f"--raw-data={raw_path}", f"--outfile={output_path}"])

    assert exit_code == 0
    assert output_path.exists()
    assert "Games written: 1" in capsys.readouterr().out


def test_cli_reports_missing_input_and_exits_with_error(tmp_path, capsys):
    import cw2

    exit_code = cw2.main([f"--raw-data={tmp_path / 'nope.zst'}", f"--outfile={tmp_path / 'out.csv'}"])
    assert exit_code == 1
    assert "Input file not found" in capsys.readouterr().err


def test_cli_rejects_unknown_argument():
    import cw2

    with pytest.raises(SystemExit) as exit_info:
        cw2.main(["--not-a-real-option"])
    assert exit_info.value.code != 0


def test_cli_requires_both_preprocessing_arguments(tmp_path):
    import cw2

    with pytest.raises(SystemExit) as exit_info:
        cw2.main([f"--raw-data={tmp_path / 'games.pgn.zst'}"])
    assert exit_info.value.code != 0
