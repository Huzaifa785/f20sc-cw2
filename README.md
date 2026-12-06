# F20SC CW2 — Chess Data Analytics

Turns raw Lichess chess games into useful insights: which openings are popular, which players
improved the most, and which players play alike. Built in Python for the F20SC Industrial
Programming coursework.

**New to the project? Follow [CONTRIBUTING.md](CONTRIBUTING.md)** to set it up, get the data and work on your branch.

**Results and charts: see [results/RESULTS.md](results/RESULTS.md)**: opening popularity, most improved
players, and what we learned from them.

![The 8 most popular openings, by time control](results/openings_by_time_control.png)

## Quick start

```bash
pip install -r requirements.txt
curl -gL -o data/raw/small.pgn.zst "https://marko.doko.foo/F2[01]SC/CW2/datasets/small.pgn.zst"
python cw2.py --raw-data=data/raw/small.pgn.zst --outfile=data/processed/games.csv
```

## Architecture

```mermaid
flowchart LR
    RAW["Raw games<br/>data/raw/small.pgn.zst"] --> PRE["Preprocessing<br/>src/preprocessing/processor.py"]
    PRE --> CSV[("Clean data<br/>data/processed/games.csv")]
    CSV --> OPEN["Opening popularity<br/>src/analytics/openings.py"]
    CSV --> IMP["Most improved players<br/>src/analytics/improvements.py"]
    CSV --> SIM["Player similarity<br/>src/analytics/similarity.py"]
    OPEN --> APP["cw2.py (command line)<br/>src/gui (GUI)"]
    IMP --> APP
    SIM --> APP
```

Preprocessing runs once and writes a CSV. Everything else reads that CSV, so the raw file
never has to be read again. Preprocessing, opening popularity and most improved players are done;
player similarity and the GUI are in progress.

## Analytics commands

These use the exact invocations from the coursework brief. `--datafile` is the preprocessed CSV
(if left out, `data/processed/games.csv` is used).

**A. Opening popularity**: a bar chart of the openings used in at least 1% of the selected games.

```bash
python cw2.py --datafile=data/processed/games.csv --popular-openings --time-control=blitz --min-rating=1500 --max-rating=2000
```

`--time-control`, `--min-rating` and `--max-rating` are optional. Without a time control, all games are
used; without a rating bound, that side has no limit. The range uses `GameRating` and includes both ends.
The chart opens in a window; add `--chart=openings.png` to save it to a file instead.

**B. Top 10 most improved players**: improvement = last post-game rating − first pre-game rating.

```bash
python cw2.py --datafile=data/processed/games.csv --top10 --time-control=rapid
```

`--time-control` must be `bullet`, `blitz` or `rapid` (Lichess keeps a separate rating for each).
Shows each player's initial rating, final rating, improvement and games played.

**What preprocessing does to each game**

```mermaid
flowchart LR
    A["Read the next game<br/>(headers only)"] --> B{"Has players, ratings,<br/>date and a bullet / blitz /<br/>rapid time control?"}
    B -- no --> C["Skip it and<br/>count the reason"]
    B -- yes --> D["Work out post-game ratings,<br/>game rating, main opening,<br/>category and timestamp"]
    D --> E["Write one CSV row"]
```

The file is read one game at a time, so it uses about 35 MB of memory however big the input is.

## Project structure

```text
cw2.py                      entry point (command line, and later the GUI)
src/preprocessing/          raw .pgn.zst -> games.csv
src/analytics/              the three analyses
src/gui/                    the GUI
tests/                      unit tests (python -m pytest tests/ -v)
make_results.py             makes the charts in results/
results/                    charts and RESULTS.md (what we learned)
notebooks/                  dataset exploration, with charts
data/raw/                   downloaded dataset (not in Git)
data/processed/             generated CSV (not in Git)
```

## What we learned about the data

From exploring `small.pgn.zst` (details and charts in
[notebooks/preprocessing_exploration.ipynb](notebooks/preprocessing_exploration.ipynb)):

- **It's big but tidy.** 558,411 games from 1–19 August 2026. No missing player names, and no broken ratings or dates.
- **It's a sample, not every game.** So a player's games in the file aren't all the games they played.
- **Most games are fast.** Blitz is the most common (about 47% of what we keep), then bullet (36%), then rapid (17%).
- **Very short and very long games are left out.** Under 30 seconds (UltraBullet), 25 minutes or more (Classical), and games with no clock. That's about 1.7% of games.
- **A few games don't say how ratings changed.** About 0.4%. We keep them but leave their after-game ratings blank, instead of guessing.
- **A few games have no opening.** About 0.2%, mostly abandoned games where nobody made a move. We keep them and call the opening `Unknown`.
- **Opening names get much simpler.** Cutting off the part after the colon turns about 1,700 names into about 135. The Sicilian Defense and Queen's Pawn Game are the most popular, about 9% of games each.
- **Most players are rated 1000–2300.** 1500 is the most common single rating, because that's where new accounts start.
- **The games are not in time order.** About 7% of games come before the game above them, so always sort by time first.

Result: **548,735 games** (98.3%) are written to the CSV.

## The CSV (please don't rename these columns)

| Column | Type | Example | Meaning |
|---|---|---|---|
| `White`, `Black` | text | `DevaanshT` | Lichess usernames |
| `WhiteElo`, `BlackElo` | integer | `1372` | pre-game ratings |
| `WhitePostElo`, `BlackPostElo` | integer, **can be empty** | `1364` | pre-game rating + rating change; empty when the game didn't record it (2,258 games) |
| `GameRating` | decimal | `1827.5` | `(WhiteElo + BlackElo) / 2` |
| `Opening` | text | `Modern Defense` | opening without the variation; `Unknown` if not recorded (926 games) |
| `TimeControl` | text | `blitz` | `bullet`, `blitz` or `rapid` |
| `Timestamp` | date-time (UTC) | `2026-08-01 00:00:01` | when the game was played |

Load it with pandas like this:

```python
import pandas as pd

games = pd.read_csv(
    "data/processed/games.csv",
    dtype={"WhiteElo": "Int64", "BlackElo": "Int64", "WhitePostElo": "Int64", "BlackPostElo": "Int64"},
    parse_dates=["Timestamp"],
    keep_default_na=False,                                   # keeps usernames like "NA" as text
    na_values={"WhitePostElo": [""], "BlackPostElo": [""]},  # empty post ratings become <NA>
)
games = games.sort_values("Timestamp")                       # rows are not in time order
```

`Int64` lets an integer column have missing values. Find them with `games["WhitePostElo"].isna()`.

**Watch out for**

- **Most improved players:** a player's last game may have a blank after-game rating. Don't treat it as 0.
- **Opening popularity:** decide whether to show or hide `Unknown`.
