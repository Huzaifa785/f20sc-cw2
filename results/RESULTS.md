# Results

These results use `data/processed/games.csv`, which has 548,735 games from Lichess played between
1 and 19 August 2026 (it is a random sample, not every game). The charts can be made again with
`python make_results.py`.

## 1. The games

![Games per time control](time_controls.png)

Blitz is the most played time control (47% of games), then bullet (36%) and rapid (17%).

![Game ratings](game_ratings.png)

The median game rating is about 1660 and 80% of games are between about 1120 and 2150.

![Games per hour](games_per_hour.png)

Most games are played in the afternoon (UTC). The busiest hour is 15:00 with about 1,700 games an
hour, and the quietest is 02:00, which has about 2.6 times fewer games.

## 2. Opening popularity

![Openings in at least 1% of games](openings_all.png)

30 openings are used in at least 1% of games and together they make up 83% of all games. The most
popular ones are the Sicilian Defense (9.7%) and the Queen's Pawn Game (9.3%), then the French
Defense (6.4%), Caro-Kann (5.6%) and Scandinavian (5.5%).

![Openings by time control](openings_by_time_control.png)

Most openings are about as popular in every time control. The Italian Game is different: it is
2.5% of bullet games, 4.3% of blitz and 7.1% of rapid. The King's Pawn Game does the same
(2.1%, 3.2%, 5.0%). We think this is because players have more time in slower games.

![Openings by rating](openings_by_rating.png)

The Sicilian gets much more popular as the rating goes up: 3.4% of games below 1000 but 12.9% at
2000-2249. The Queen's Pawn Game does the opposite: 10.5% below 1000 and 6.2% at 2500+. This shows
why the rating filter in the opening popularity task is useful.

## 3. Most improved players

Improvement is the rating after a player's last game minus the rating before their first game, in
one time control.

![Most improved, bullet](most_improved_bullet.png)

![Most improved, blitz](most_improved_blitz.png)

![Most improved, rapid](most_improved_rapid.png)

The biggest improvements are +1,154 (bullet), +1,071 (blitz) and +1,106 (rapid). In blitz and rapid
most of the top 10 are new accounts: 6 of the blitz top 10 and 5 of the rapid top 10 started at
1500, which is the rating new Lichess accounts start with. Lichess changes the rating of a new account
a lot at first (the biggest jump in one game in the data is +700, and it happens 15 times), and half of
these players only played one game. In bullet none of the top 10 started at 1500 and they played
between 2 and 11 games, so these look more like normal players having a good run.

## 4. Player similarity

Example: the players most similar to `maia1`, who played 184 games (7.6% bullet, 24.5% blitz,
67.9% rapid).

```bash
python cw2.py --players-similar-to=maia1 --time-formats
```

| Player | Distance | Games | bullet | blitz | rapid |
|---|---|---|---|---|---|
| dimasic1 | 4.34 | 9 | 11.1 | 22.2 | 66.7 |
| gustavsson7 | 7.33 | 8 | 12.5 | 25.0 | 62.5 |
| Franciscokappa | 9.33 | 7 | 0.0 | 28.6 | 71.4 |

With `--black-openings`, maia1's favourite opening as Black is the Italian Game (8.4% of 107 games)
and the closest player is Shingaigm (11.8%, distance 3.35).

There are 497,613 different players. 52% of them only played one game in the data and 84% played
three or fewer, so 93% of players only played one time control. Because of this, lots of players have
exactly the same distance, so when there is a tie we put the player with more games first.

## 5. Performance on the three datasets

We ran everything on the three datasets from the course page on a MacBook (Apple silicon, 24 GB RAM,
Python 3.14).

Preprocessing:

| Dataset | File size | Games read | Games kept | CSV size | Time | Peak memory |
|---|---|---|---|---|---|---|
| `small.pgn.zst` | 261 MB | 558,411 | 548,735 | 49 MB | 20 s | 106 MB |
| `lichess_db_standard_rated_2026-08-01.pgn.zst` (1 day) | 1.5 GB | 3,124,049 | 3,081,891 | 274 MB | 1 min 40 s | 113 MB |
| `lichess_db_standard_rated_2026-08-01_2026-08-07.pgn.zst` (1 week) | 10.1 GB | 20,844,522 | 20,481,275 | 1.9 GB | 11 min 19 s | 113 MB |

The memory stays low for every file because the games are read one at a time and only the headers are
read. The time goes up with the file size (about 30,000 games per second).

Analysis:

| Step | small | 1 day | 1 week |
|---|---|---|---|
| Load the CSV | 0.3 s | 1.4 s | 10 s |
| List of players for the GUI search | 0.3 s | 1.0 s | 7.6 s |
| Opening popularity | under 0.1 s | 0.1-0.2 s | 0.6-1.6 s |
| Top 10 most improved | 0.1-0.3 s | 0.3-0.6 s | 2.0-3.4 s |
| Similar players | 0.7-1.8 s | 2.2-3.1 s | 11.9-13.6 s |
| Peak memory | 0.7 GB | 1.7 GB | 7 GB |

Everything works on all three datasets and the Sicilian Defense is the most popular opening in each
one (9.7%). The analysis keeps the whole CSV in memory, so the week file needs about 7 GB of RAM, which
is fine on a 16 GB laptop but might be too much for an 8 GB one.

## 6. Limits

- The small dataset is a random sample, so we don't see every game a player played. "First" and
  "last" game mean first and last in the data.
- The data only covers August 2026.
- About 0.4% of games have no rating change recorded. For the most improved players we use the last
  rating we know for that player in that case.
