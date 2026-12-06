# Chess Data Analytics (F20SC Coursework 2)

A Python 3 application that preprocesses Lichess chess games and analyses them: opening popularity,
the most improved players and player similarity, from the command line or a GUI.

![Overview page of the GUI](docs/overview.png)

## How to run it

You need **Python 3.10 or newer** (we used 3.14) with **tkinter** for the GUI. Run every command from this
folder (the one with `cw2.py` in it).

**1. Create a virtual environment and install the libraries**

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

**2. Download the dataset** (262 MB, not included in the zip) into `data/raw/`:

```bash
curl -gL -o data/raw/small.pgn.zst "https://marko.doko.foo/F2[01]SC/CW2/datasets/small.pgn.zst"
```

On Windows use `curl.exe` instead of `curl`. You can also download it in a browser from
https://marko.doko.foo/F2[01]SC/CW2/datasets/ and move it into `data/raw/`. Do not unzip it.

**3. Preprocess it** (about 20 seconds):

```bash
python cw2.py --raw-data=data/raw/small.pgn.zst --outfile=data/processed/games.csv
```

**4. Start the GUI:**

```bash
python cw2.py
```

It opens on the Overview page with the dataset already loaded. Preprocessing can also be done in the GUI
(Preprocess raw data page), so step 3 is optional if you prefer to do it there.

**5. Or use the command line** (the invocations from the coursework brief):

```bash
python cw2.py --datafile=data/processed/games.csv --popular-openings --time-control=blitz --min-rating=1500 --max-rating=2000
python cw2.py --datafile=data/processed/games.csv --top10 --time-control=rapid
python cw2.py --datafile=data/processed/games.csv --players-similar-to=maia1 --time-formats
python cw2.py --datafile=data/processed/games.csv --players-similar-to=maia1 --black-openings
```

`--time-control`, `--min-rating` and `--max-rating` are optional for `--popular-openings`. The chart opens in
a window; add `--chart=openings.png` to save it instead.

**6. Run the tests:**

```bash
python -m pytest tests/ -v
```

### If something goes wrong

| Problem | Fix |
|---|---|
| `No module named '_tkinter'` | macOS with Homebrew: `brew install python-tk@3.14` (your Python version). Ubuntu: `sudo apt install python3-tk`. Python from python.org already has it. |
| `Processed data file not found` | Run step 3 first, or open a CSV with the *Open dataset* button in the GUI. |
| `curl` cannot find the file | Keep the quotes and the `-g` option, the URL contains `[` and `]`. |
| `python` not found on macOS / Linux | Use `python3`, or activate the virtual environment (step 1). |

## Feature checklist

| Feature | Status |
|---|---|
| **CLI functionality** | |
| Data preprocessing | fully implemented |
| Opening popularity | fully implemented |
| Most improved players | fully implemented |
| Player similarity | fully implemented (both metrics, modular: a new metric plugs into the same sorting function) |
| **GUI functionality** | |
| Functional interface for implemented features | fully implemented (preprocessing and all three analyses in one session) |
| User input restricted to legal values where possible | fully implemented (time controls are buttons, ratings accept whole numbers only, players are picked from names in the dataset) |

## How it works

```mermaid
flowchart LR
    RAW["Raw games<br/>data/raw/small.pgn.zst"] --> PRE["Preprocessing<br/>src/preprocessing/processor.py"]
    PRE --> CSV[("Processed data<br/>data/processed/games.csv")]
    CSV --> OPEN["Opening popularity<br/>openings.py"]
    CSV --> IMP["Most improved players<br/>improvements.py"]
    CSV --> SIM["Player similarity<br/>similarity.py"]
    OPEN --> APP["cw2.py (command line)<br/>src/gui (GUI)"]
    IMP --> APP
    SIM --> APP
```

Preprocessing reads the compressed file one game at a time (only the headers, the moves are skipped), so it
uses about 35 MB of memory however big the file is. It writes a CSV once, and every analysis reads that CSV.

```text
cw2.py                   entry point: command line, or the GUI with no arguments
src/preprocessing/       processor.py: raw .pgn.zst -> games.csv
src/analytics/           openings.py, improvements.py, similarity.py, overview.py
src/gui/                 app.py (main window), screens.py (pages), widgets.py, theme.py
src/utils/               data_loader.py (loads and checks the CSV), validators.py
tests/                   unit tests
notebooks/               dataset exploration
results/                 charts and RESULTS.md (what we found in the data)
make_results.py          makes the charts in results/
data/raw, data/processed downloaded and generated data (not in the zip)
```

**Player similarity is modular.** A metric is a function `metric(games, player)` that returns the other
players with a `Distance` and a `Games` column. `most_similar_players(games, player, metric)` takes the metric
as an argument, so a new metric only needs a new function added to `METRICS` in `similarity.py`; the sorting
code does not change and the GUI lists the new metric automatically.

## Preprocessed data format

`data/processed/games.csv`, one row per game:

| Column | Type | Meaning |
|---|---|---|
| `White`, `Black` | text | Lichess usernames |
| `WhiteElo`, `BlackElo` | integer | ratings before the game |
| `WhitePostElo`, `BlackPostElo` | integer, can be empty | rating before the game + rating change; empty when the game has no rating change (never guessed) |
| `GameRating` | decimal | `(WhiteElo + BlackElo) / 2` |
| `Opening` | text | opening without the variation (`"Englund Gambit: Stockholm Variation"` -> `"Englund Gambit"`), `Unknown` if not recorded |
| `TimeControl` | text | `bullet`, `blitz` or `rapid` (estimated duration = initial + 40 x increment) |
| `Timestamp` | date-time, UTC | `UTCDate` + `UTCTime`, e.g. `2026-08-01 00:00:01` |

Games in other time controls (UltraBullet, Classical, correspondence) are left out. On `small.pgn.zst`
558,411 games are read and 548,735 are written.

## Results

What we found in the data, with charts: [results/RESULTS.md](results/RESULTS.md).
How we explored the raw data before writing the preprocessing: `notebooks/preprocessing_exploration.ipynb`.
