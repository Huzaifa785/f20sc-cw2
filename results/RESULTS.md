# Results: what the data shows

Everything here comes from `data/processed/games.csv`: **548,735 games** played on Lichess between
1 and 19 August 2026 (a random sample). To make the charts again:

```bash
python make_results.py
```

## 1. The games

![Games per time control](time_controls.png)

- **Blitz is the most popular** (47% of games), then bullet (36%), then rapid (17%).

![Game ratings](game_ratings.png)

- **A typical game is rated about 1660.** 80% of games are between about 1120 and 2150.
- The shape is a smooth bell curve: very weak and very strong games are both rare.

![Games per hour](games_per_hour.png)

- **The busiest time is the afternoon in UTC**, peaking at 15:00 with about 1,700 games an hour.
- The quietest time is 02:00 UTC, with about 2.6 times fewer games.

## 2. Opening popularity (A)

![Openings in at least 1% of games](openings_all.png)

- **30 openings are each used in at least 1% of games**, and together they cover 83% of all games.
- **The Sicilian Defense (9.7%) and Queen's Pawn Game (9.3%)** are the clear favourites,
  followed by the French Defense (6.4%), Caro-Kann (5.6%) and Scandinavian (5.5%).

![Openings by time control](openings_by_time_control.png)

- **Most openings are equally popular at every speed.** The big exception is the
  **Italian Game**: 2.5% of bullet games, 4.3% of blitz and 7.1% of rapid. The King's Pawn Game
  follows the same pattern (2.1% → 3.2% → 5.0%). A likely reason: with more time on the clock,
  players are happier to play classical, slower-developing openings.
- The Sicilian is most popular in blitz (10.7%).

![Openings by rating](openings_by_rating.png)

- **Stronger players choose the Sicilian far more often.** Below 1000 it is only 3.4% of games;
  at 2000–2249 it is 12.9%.
- **The Queen's Pawn Game goes the other way**: 10.5% of games below 1000, but only 6.2% at 2500+.
  A likely reason: beginners often play simple, "safe" moves, while stronger players pick sharper,
  more studied openings like the Sicilian.
- So a "most popular opening" depends a lot on the rating range you choose, which is why the
  rating filter matters.

## 3. Most improved players (B)

Improvement = rating after the player's last game − rating before their first game, in one time control.

![Most improved, bullet](most_improved_bullet.png)

![Most improved, blitz](most_improved_blitz.png)

![Most improved, rapid](most_improved_rapid.png)

- **The biggest improvements are huge**: +1,154 in bullet, +1,071 in blitz and +1,106 in rapid.
- **In blitz and rapid, the lists are mostly brand-new accounts.** 6 of the top 10 in blitz and
  5 of the top 10 in rapid started at 1500, the rating every new Lichess account starts with.
  Lichess changes a new account's rating very quickly while it works out how strong the player
  really is: +700 is the biggest jump in a single game in the whole dataset, and it happens 15 times.
  Half of the blitz and rapid top 10 played just **one** game in the data.
- **Bullet is different**: none of the top 10 started at 1500, and each played 2 to 11 games.
  These look more like established players having a very good run.
- So the "most improved" list mostly shows **new players finding their real level**, not players
  getting better over time. This is worth keeping in mind when reading the results.

## 4. Player similarity (C)

Example: the 10 players most similar to `maia1` (184 games: 7.6% bullet, 24.5% blitz, 67.9% rapid).

```bash
python cw2.py --players-similar-to=maia1 --time-formats
```

| Player | Distance | Games | bullet | blitz | rapid |
|---|---|---|---|---|---|
| dimasic1 | 4.34 | 9 | 11.1 | 22.2 | 66.7 |
| gustavsson7 | 7.33 | 8 | 12.5 | 25.0 | 62.5 |
| Franciscokappa | 9.33 | 7 | 0.0 | 28.6 | 71.4 |

With `--black-openings`, maia1's favourite opening as Black is the Italian Game (8.4% of 107 games),
and the closest player is Shingaigm (11.8%, distance 3.35).

- **Most players only appear a few times.** There are 497,613 different players; 52% played just one
  game in the data and 85% played three or fewer.
- **So most players play only one time format here** (93% of players), and very many players have
  *exactly* the same distance. To pick a sensible top 10, ties go to the player with more games,
  because their percentages are based on more evidence.
- **Favourite openings as Black follow overall popularity**: the Sicilian (9.1% of players),
  Queen's Pawn Game (8.3%) and French Defense (7.2%) are the most common favourites.

## 5. Performance on the three datasets

We ran preprocessing and every analysis on all three datasets from the course page
(MacBook, Apple silicon, 24 GB RAM, Python 3.14).

**Preprocessing**

| Dataset | File size | Games read | Games kept | CSV size | Time | Peak memory |
|---|---|---|---|---|---|---|
| `small.pgn.zst` (sample of 1–19 Aug) | 262 MB | 558,411 | 548,735 | 49 MB | 20 s | 35 MB |
| `..._2026-08-01.pgn.zst` (1 Aug) | 1.5 GB | 3,124,049 | 3,081,891 | 274 MB | 1 min 40 s | 113 MB |
| `..._2026-08-01_2026-08-07.pgn.zst` (1–7 Aug) | 10.1 GB | 20,844,522 | 20,481,275 | 1.9 GB | 11 min 19 s | 113 MB |

- **Memory stays flat** however big the file is, because the file is read one game at a time and only the
  headers are parsed (the moves are skipped).
- **Time grows in line with the file size**, at about 30,000 games per second.

**Analysis** (after loading the CSV)

| Step | small | 1 day | 1 week |
|---|---|---|---|
| Load the CSV | 0.3 s | 1.4 s | 10 s |
| List of players for the GUI search | 0.3 s (497,613 players) | 1.0 s (605,985) | 7.6 s (1,187,541) |
| Opening popularity | under 0.1 s | 0.1–0.2 s | 0.6–1.6 s |
| Top 10 most improved (per time control) | 0.1–0.3 s | 0.3–0.6 s | 2.0–3.4 s |
| Similar players (per metric) | 0.7–1.8 s | 2.2–3.1 s | 11.9–13.6 s |
| **Peak memory** | **0.7 GB** | **1.7 GB** | **7 GB** |

- Everything works on all three datasets, and the results agree: the Sicilian Defense is the most popular
  opening in each one (9.7% of games).
- The analyses hold the whole CSV in memory, so memory grows with the dataset. The week-long file needs about
  7 GB, which is fine on a 16 GB machine but could be too much for an 8 GB one.

## 6. Limits of the data

- The file is a **random sample** of Lichess games, so we don't see every game a player played.
  A player's "first" and "last" game are their first and last game *in this sample*.
- It covers only 19 days in August 2026, so the results describe that period only.
- About 0.4% of games did not record how ratings changed. For the most improved players we use
  each player's last known rating in that case (see the README).
