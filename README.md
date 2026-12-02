# F20SC CW2 — Chess Data Analytics

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

All commands below are run from the project root.

## Preprocessing

```bash
python cw2.py --raw-data=data/raw/small.pgn.zst --outfile=data/processed/games.csv
```

This reads the compressed Lichess PGN one game at a time (only headers are read; moves are skipped)
and writes `data/processed/games.csv`. On `small.pgn.zst` it takes about 20 seconds and around 35 MB of memory.

Result for `small.pgn.zst`:

| | Games |
|---|---|
| Read | 558,411 |
| Written | 548,735 (bullet 197,458 · blitz 255,849 · rapid 95,428) |
| Skipped: time control not bullet/blitz/rapid (UltraBullet < 30 s, Classical ≥ 1500 s) | 9,111 |
| Skipped: no time control (`-`, correspondence games) | 565 |
| Kept with empty `WhitePostElo`/`BlackPostElo` (no rating diff in PGN) | 2,258 |
| Kept with `Opening = "Unknown"` (PGN had `?`) | 926 |

Errors (missing / empty / non-Zstandard / corrupt / truncated input, output that cannot be written,
unknown arguments) are printed to stderr and the program exits with a non-zero code. A failed run
never leaves a half-written CSV behind.

### CSV schema (integration contract — do not rename columns)

| Column | Type | Empty allowed? | Example | Meaning |
|---|---|---|---|---|
| `White` | string | no | `DevaanshT` | White player's Lichess username (case kept as in PGN) |
| `Black` | string | no | `chessithebest` | Black player's username |
| `WhiteElo` | integer | no | `1372` | White **pre-game** rating |
| `BlackElo` | integer | no | `1376` | Black pre-game rating |
| `WhitePostElo` | integer | **yes** | `1364` | `WhiteElo + WhiteRatingDiff`; empty if the PGN had no rating diff |
| `BlackPostElo` | integer | **yes** | `1385` | `BlackElo + BlackRatingDiff`; empty if the PGN had no rating diff |
| `GameRating` | float | no | `1374.0` / `1827.5` | `(WhiteElo + BlackElo) / 2` |
| `Opening` | string | no | `Modern Defense` | Main opening (text before the first `:`), or `Unknown` |
| `TimeControl` | string | no | `bullet` | Always one of `bullet`, `blitz`, `rapid` (lowercase) |
| `Timestamp` | datetime (UTC) | no | `2026-08-01 00:00:01` | `UTCDate` + `UTCTime`, format `YYYY-MM-DD HH:MM:SS` |

Rules behind the values:

- Time-control category uses estimated duration `initial + 40 × increment` seconds:
  bullet 30–179, blitz 180–479, rapid 480–1499. Other games are not in the CSV.
- Missing values are never invented. An empty post-game rating means "unknown", not 0.
- Opening names such as `London System, with Bd3` keep their comma part (only the colon is used to split).

### How to load it (analytics and GUI)

```python
import pandas as pd

games = pd.read_csv(
    "data/processed/games.csv",
    dtype={"WhiteElo": "Int64", "BlackElo": "Int64",
           "WhitePostElo": "Int64", "BlackPostElo": "Int64", "GameRating": "float64"},
    parse_dates=["Timestamp"],
    keep_default_na=False,                                   # usernames like "NA" or "null" stay strings
    na_values={"WhitePostElo": [""], "BlackPostElo": [""]},  # only these columns can be empty
)
```

- `Int64` (capital I) is pandas' nullable integer type, so missing post-game ratings show as `<NA>`
  instead of turning the whole column into floats. Check them with `games["WhitePostElo"].isna()`.
- Without `keep_default_na=False`, pandas would turn a username such as `NA` or `null` into a missing value.

### Notes for each analysis

**Important for everyone: the CSV is in file order, which is *not* chronological** (about 7% of games
are earlier than the row before them). Always sort by `Timestamp` when order matters:
`games = games.sort_values("Timestamp", kind="stable")`.

- **Opening popularity:** filter by `TimeControl` and by `GameRating` range, then use
  `Opening.value_counts(normalize=True)`. Decide whether `Unknown` should be shown or excluded
  (926 games, about 0.2%).
- **Most improved players:** improvement = last post-game rating − first pre-game rating, per player,
  within one time control. A player appears in both `White` and `Black`, so combine the two sides first.
  If a player's **last** game has an empty post-game rating, decide whether to use their last game *with*
  a post-game rating or to exclude them; please do not treat the empty value as 0.
  Also note the file is a *subset* of Lichess games, so a player's consecutive rows are often not
  consecutive real games.
- **Player similarity:** time-control percentages come from `TimeControl`; favourite opening as Black
  comes from rows where the player is in `Black`. The GUI can take its list of valid player names,
  openings and time controls directly from the CSV.

### Preprocessing functions (`src/preprocessing/processor.py`)

| Function | What it does |
|---|---|
| `preprocess(raw_path, output_path, progress_callback=None)` | Whole pipeline; returns a statistics dict. Raises `PreprocessingError` on failure. GUI: pass a `progress_callback(games_read)`. |
| `format_statistics(statistics)` | Statistics as readable text (for CLI or GUI). |
| `open_pgn_stream(path)` | Validates the input (exists, Zstandard, not truncated) and returns a decompressing text stream. |
| `process_game_headers(headers)` | One game → `(row, None)` or `(None, skip_reason)`. |
| `parse_rating`, `calculate_post_rating`, `calculate_game_rating` | Rating helpers. |
| `extract_main_opening` | `"Englund Gambit: Stockholm Variation"` → `"Englund Gambit"`; `?` → `Unknown`. |
| `estimate_duration`, `classify_time_control` | `"180+2"` → `260` → `"blitz"`. |
| `combine_timestamp` | `"2026.08.01"`, `"00:00:01"` → `"2026-08-01 00:00:01"`. |

### Tests

```bash
python -m pytest tests/test_processor.py -v
```

### Dataset exploration

`notebooks/preprocessing_exploration.ipynb` documents what the raw data looks like and why the
preprocessing rules were chosen.
