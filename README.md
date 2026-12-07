# Chess Data Analytics - F20SC Coursework 2

This program preprocesses Lichess chess games and then analyses them: which openings are popular,
which players improved the most, and which players are similar. It can be used from the command line
or with a GUI.

![Overview page of the GUI](docs/overview.png)

## How to run it

You need Python 3.10 or newer (we used 3.14) and tkinter for the GUI. Run all commands from this folder.

1. Create a virtual environment and install the libraries.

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

2. Download the dataset (261 MB, not included in the zip) into `data/raw/`. Don't unzip it.
   ```bash
   curl -gL -o data/raw/small.pgn.zst "https://marko.doko.foo/F2[01]SC/CW2/datasets/small.pgn.zst"
   ```
   On Windows use `curl.exe`. It can also be downloaded in a browser from
   https://marko.doko.foo/F2[01]SC/CW2/datasets/ and then moved into `data/raw/`.

3. Preprocess it (takes about 20 seconds):
   ```bash
   python cw2.py --raw-data=data/raw/small.pgn.zst --outfile=data/processed/games.csv
   ```

4. Start the GUI:
   ```bash
   python cw2.py
   ```
   It opens on the Overview page with the dataset loaded. Preprocessing can also be done from the GUI
   (Preprocess raw data page).

5. Or use the command line:
   ```bash
   python cw2.py --datafile=data/processed/games.csv --popular-openings --time-control=blitz --min-rating=1500 --max-rating=2000
   python cw2.py --datafile=data/processed/games.csv --top10 --time-control=rapid
   python cw2.py --datafile=data/processed/games.csv --players-similar-to=maia1 --time-formats
   python cw2.py --datafile=data/processed/games.csv --players-similar-to=maia1 --black-openings
   ```
   For `--popular-openings` the time control and ratings are optional. The chart opens in a window,
   or `--chart=openings.png` saves it to a file instead.

6. Run the tests:
   ```bash
   python -m pytest tests/ -v
   ```

Common problems:

- `No module named '_tkinter'`: on macOS with Homebrew run `brew install python-tk@3.14` (use your
  Python version), on Ubuntu run `sudo apt install python3-tk`.
- `Processed data file not found`: do step 3 first, or open a CSV with the Open dataset button.
- curl can't find the file: keep the quotes and `-g`, because the URL has `[` and `]` in it.

## Feature checklist

| Feature | Status |
|---|---|
| **CLI functionality** | |
| Data preprocessing | fully implemented |
| Opening popularity | fully implemented |
| Most improved players | fully implemented |
| Player similarity | fully implemented (both metrics, modular) |
| **GUI functionality** | |
| Functional interface for implemented features | fully implemented |
| User input restricted to legal values where possible | fully implemented |

## How it works

```text
data/raw/small.pgn.zst  ->  preprocessing  ->  data/processed/games.csv  ->  analysis  ->  CLI / GUI
```

Preprocessing reads the compressed file one game at a time and only reads the headers (it skips the
moves), so it uses very little memory even for big files. It writes a CSV once, and all the analysis
tasks read that CSV.

```text
cw2.py                  starts the GUI (no arguments) or runs a command line task
src/preprocessing/      processor.py: .pgn.zst -> games.csv
src/analytics/          openings.py, improvements.py, similarity.py, overview.py
src/gui/                app.py (main window), screens.py (pages), widgets.py, theme.py
src/utils/              data_loader.py (loads and checks the CSV), validators.py
tests/                  unit tests
notebooks/              exploring the raw data before writing the preprocessing
results/                charts and RESULTS.md
make_results.py         makes the charts in results/
```

Player similarity is modular. A metric is a function `metric(games, player)` that returns the other
players with a `Distance` and a `Games` column. `most_similar_players(games, player, metric)` takes the
metric as an argument, so to add a new metric you only write a new function and add it to `METRICS`
in `similarity.py`. The sorting function doesn't change and the GUI shows the new metric automatically.

## Preprocessed data format

`data/processed/games.csv` has one row per game:

| Column | Type | Meaning |
|---|---|---|
| `White`, `Black` | text | player names |
| `WhiteElo`, `BlackElo` | integer | ratings before the game |
| `WhitePostElo`, `BlackPostElo` | integer, can be empty | rating before the game + rating change (empty if the game has no rating change) |
| `GameRating` | decimal | `(WhiteElo + BlackElo) / 2` |
| `Opening` | text | opening name without the variation, or `Unknown` |
| `TimeControl` | text | `bullet`, `blitz` or `rapid` (estimated duration = initial + 40 x increment) |
| `Timestamp` | date-time (UTC) | `UTCDate` and `UTCTime` combined, e.g. `2026-08-01 00:00:01` |

Games in other time controls are left out. For `small.pgn.zst`, 558,411 games are read and 548,735
are kept.

## Results

What we found in the data, and how long everything takes on the three datasets:
[results/RESULTS.md](results/RESULTS.md).
