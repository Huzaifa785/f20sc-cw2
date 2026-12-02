# F20SC CW2 — Chess Data Analytics

## Getting started (step by step)

Do this once, on your own computer. Run every command from the project folder.

**1. Clone the repository**

```bash
git clone https://github.com/Huzaifa785/f20sc-cw2.git
cd f20sc-cw2
```

**2. Create a virtual environment and install the libraries**

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Activate the environment again (the second line) every time you open a new terminal.
To open the notebook you also need `pip install jupyter`.

**3. Download the dataset** into `data/raw/` (see [Getting the data](#getting-the-data)):

```bash
curl -gL -o data/raw/small.pgn.zst "https://marko.doko.foo/F2[01]SC/CW2/datasets/small.pgn.zst"
```

**4. Create the processed CSV** (about 20 seconds)

```bash
python cw2.py --raw-data=data/raw/small.pgn.zst --outfile=data/processed/games.csv
```

You should see `Games written: 548735`.

**5. Check the tests pass**

```bash
python -m pytest tests/ -v
```

## Working on your part (branches)

Everyone works on their own branch, so we don't overwrite each other's work on `main`.

| Part | Files |
|---|---|
| Preprocessing | `src/preprocessing/`, `tests/test_processor.py` |
| Analytics | `src/analytics/`, `tests/test_openings.py`, `tests/test_improvements.py`, `tests/test_similarity.py` |
| GUI | `src/gui/`, and the GUI / analytics commands in `cw2.py` |

**1. Start from the latest `main` and create your branch**

```bash
git checkout main
git pull
git checkout -b analytics        # or: gui
```

**2. Work and save your changes regularly**

```bash
git status                       # see what changed
git add src/analytics tests      # add the files you changed
git commit -m "Add opening popularity"
```

**3. Push your branch to GitHub**

```bash
git push -u origin analytics     # first push of the branch
git push                         # every push after that
```

**4. Open a pull request** on GitHub (*Compare & pull request* button), ask a teammate to look at it,
then merge it into `main`.

**5. Get everyone else's merged work**

```bash
git checkout main
git pull
git checkout analytics
git merge main                   # brings the latest main into your branch
```

If `git merge` reports a conflict, open the files it lists, keep the right version of the
lines between `<<<<<<<` and `>>>>>>>`, then `git add` those files and `git commit`.

**Rules**

- Never commit the data files. `.gitignore` already stops this, so don't use `git add -f` on them.
- Don't rename or remove the CSV columns. The analytics and GUI depend on them (see the schema below).
- Run `python -m pytest tests/ -v` before pushing.
- Pull `main` before you start each work session.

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
