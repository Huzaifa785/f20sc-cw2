# Contributing

How to set up the project on your computer and work on your part without breaking anyone else's.
Run every command from the project folder.

## 1. Set up (once)

**Clone the repository**

```bash
git clone https://github.com/Huzaifa785/f20sc-cw2.git
cd f20sc-cw2
```

**Create a virtual environment and install the libraries**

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

**The GUI needs tkinter.** It comes with Python from python.org and on Windows. Check with
`python -c "import tkinter"`; if that fails:

- macOS with Homebrew Python: `brew install python-tk@3.14` (use your Python version, e.g. `@3.12`)
- Ubuntu / Debian: `sudo apt install python3-tk`

## 2. Get the data

The dataset is too big for Git (about 260 MB), so everyone downloads it themselves from the
coursework datasets page: https://marko.doko.foo/F2[01]SC/CW2/datasets/

Put it in `data/raw/` and don't unzip it (the code reads the `.zst` file directly). From the terminal
(`-g` is needed because the URL contains `[` and `]`):

```bash
curl -gL -o data/raw/small.pgn.zst "https://marko.doko.foo/F2[01]SC/CW2/datasets/small.pgn.zst"
```

| File | Size | Contents |
|---|---|---|
| `small.pgn.zst` | 262 MB | random selection of August 2026 games, use this for development and testing |
| `lichess_db_standard_rated_2026-08-01.pgn.zst` | 1.5 GB | all games from 1 August 2026 |
| `lichess_db_standard_rated_2026-08-01_2026-08-07.pgn.zst` | 9.4 GB | all games from 1–7 August 2026 |

The bigger files work with the same commands but take much longer to process.

## 3. Create the processed CSV

```bash
python cw2.py --raw-data=data/raw/small.pgn.zst --outfile=data/processed/games.csv
```

It takes about 20 seconds and should print `Games written: 548,735`.

## 4. Check the tests pass

```bash
python -m pytest tests/ -v
```

## 5. Work on your own branch

Everyone works on their own branch, so nobody overwrites anyone else's work on `main`.

| Part | Files |
|---|---|
| Preprocessing | `src/preprocessing/`, `tests/test_processor.py` |
| Analytics | `src/analytics/`, `tests/test_openings.py`, `tests/test_improvements.py`, `tests/test_similarity.py` |
| GUI | `src/gui/`, and the GUI / analytics commands in `cw2.py` |

**Start from the latest `main` and create your branch**

```bash
git checkout main
git pull
git checkout -b analytics        # or: gui
```

**Save your changes regularly**

```bash
git status                       # see what changed
git add src/analytics tests      # add the files you changed
git commit -m "Add opening popularity"
```

**Push your branch to GitHub**

```bash
git push -u origin analytics     # first push of the branch
git push                         # every push after that
```

**Open a pull request** on GitHub (*Compare & pull request* button), ask a teammate to look at it,
then merge it into `main`.

**Get everyone else's merged work**

```bash
git checkout main
git pull
git checkout analytics
git merge main                   # brings the latest main into your branch
```

If `git merge` reports a conflict, open the files it lists, keep the right version of the lines
between `<<<<<<<` and `>>>>>>>`, then `git add` those files and `git commit`.

## Rules

- Never commit the data files. `.gitignore` already stops this, so don't use `git add -f` on them.
- Don't rename or remove the CSV columns. The analytics and GUI depend on them (see the README).
- Run `python -m pytest tests/ -v` before pushing.
- Pull `main` before you start each work session.
