# F20SC CW2 — Chess Data Analytics

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Run everything from the project root.

## Getting the data

The raw dataset is too big for Git (about 260 MB), so download it yourself:

1. Download `small.pgn.zst` from the coursework datasets page:
   https://marko.doko.foo/F2[01]SC/CW2/datasets/
2. Put it in `data/raw/`, so the path is `data/raw/small.pgn.zst`. Don't unzip it; the code reads the `.zst` file directly.
3. Run the preprocessing command below to create `data/processed/games.csv`.

Or download it from the terminal (`-g` is needed because the URL contains `[` and `]`):

```bash
curl -gL -o data/raw/small.pgn.zst "https://marko.doko.foo/F2[01]SC/CW2/datasets/small.pgn.zst"
```

| File | Size | Contents |
|---|---|---|
| `small.pgn.zst` | 262 MB | random selection of August 2026 games, use this for development and testing |
| `lichess_db_standard_rated_2026-08-01.pgn.zst` | 1.5 GB | all games from 1 August 2026 |
| `lichess_db_standard_rated_2026-08-01_2026-08-07.pgn.zst` | 9.4 GB | all games from 1–7 August 2026 |

The bigger files work with the same command (`--raw-data=data/raw/<file>`) but take much longer to process.

## Preprocessing

```bash
python cw2.py --raw-data=data/raw/small.pgn.zst --outfile=data/processed/games.csv
```

Reads the compressed file one game at a time and writes one CSV row per usable game (about 20 seconds).

Result for `small.pgn.zst`: 558,411 games read, **548,735 written**, 9,676 skipped because their
time control is not bullet/blitz/rapid.

### CSV columns (please don't rename these)

| Column | Type | Example | Meaning |
|---|---|---|---|
| `White`, `Black` | text | `DevaanshT` | Lichess usernames |
| `WhiteElo`, `BlackElo` | integer | `1372` | pre-game ratings |
| `WhitePostElo`, `BlackPostElo` | integer, **can be empty** | `1364` | pre-game rating + rating diff; empty when the PGN had no diff (2,258 games) |
| `GameRating` | decimal | `1827.5` | `(WhiteElo + BlackElo) / 2` |
| `Opening` | text | `Modern Defense` | opening without the variation; `Unknown` if the PGN had `?` (926 games) |
| `TimeControl` | text | `blitz` | `bullet`, `blitz` or `rapid` |
| `Timestamp` | date-time (UTC) | `2026-08-01 00:00:01` | `UTCDate` + `UTCTime` |

### Loading it with pandas

```python
import pandas as pd

games = pd.read_csv(
    "data/processed/games.csv",
    dtype={"WhiteElo": "Int64", "BlackElo": "Int64", "WhitePostElo": "Int64", "BlackPostElo": "Int64"},
    parse_dates=["Timestamp"],
    keep_default_na=False,                                   # keeps usernames like "NA" as text
    na_values={"WhitePostElo": [""], "BlackPostElo": [""]},  # empty post ratings become <NA>
)
```

`Int64` lets an integer column have missing values. Find them with `games["WhitePostElo"].isna()`.

### Things to watch out for

- **Rows are not in time order.** Sort first: `games = games.sort_values("Timestamp")`.
- **Most improved players:** a player's last game may have an empty post-game rating. Don't treat it as 0.
- **Opening popularity:** decide whether to show or hide `Unknown`.
- The file is only a sample of Lichess games, so a player's games here are not all their games.

## Tests

```bash
python -m pytest tests/test_processor.py -v
```

## Dataset exploration

`notebooks/preprocessing_exploration.ipynb` shows what the raw data looks like, with charts,
and explains the preprocessing decisions.
