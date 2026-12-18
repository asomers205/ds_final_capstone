# ds_final_capstone

DS2002 Fall 2026 capstone: **ACC Reality Check**. Which ACC men's basketball teams are as good as their records, and which built their records on easy opponents?

**Team members:** Andrew, Ayan, Holden, Parker

## Sources

| Source | Address | Pulled |
|---|---|---|
| Bart Torvik team ratings (CSV) | https://barttorvik.com/2027_team_results.csv | One snapshot per day the pipeline runs. Eight snapshots: 2026-11-30 (downloaded 7:28 pm ET), 2026-12-01 (9:12 am ET), 2026-12-02 (2:46 pm ET), 2026-12-11, 2026-12-13 (6:20 pm ET), 2026-12-15, 2026-12-16, and 2026-12-17. The final results use the 2026-12-17 snapshot. |
| ESPN scoreboard (JSON) | https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?groups=2&dates=YYYYMMDD&limit=200 | Every date from 2026-11-01 through 2026-12-16 (46 dates), used in the final run on 2026-12-17 |
| ESPN game summary (JSON) | https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary?event=GAME_ID | One per finished game: 214 games through 2026-12-16, used in the final run on 2026-12-17 |

## How to run the notebook

**On a laptop**

1. `pip install pandas requests jupyter`
2. `git pull` right before you run, so you have every ratings snapshot the team has saved. If `raw/torvik/` already has a file for today, keep it; the notebook reads it instead of downloading again.
3. Open `ACC_Reality_Check.ipynb` from the repository folder and run every cell from the top.
4. Commit and push the new file in `raw/torvik/` and the updated `acc.db`.

**In Google Colab**

1. Before every run, copy any files in the repository's `raw/torvik/` that are not yet in `MyDrive/ds_final_capstone/raw/torvik/` (create the folder the first time), so Drive has every snapshot the team has saved.
2. Open the notebook in Colab and run every cell from the top. The first cell mounts Google Drive and works in `MyDrive/ds_final_capstone/`, because Colab deletes its own files when the session ends. Check that the "snapshot dates" line under the inventory cell lists the same dates as the repository's `raw/torvik/`.
3. Torvik's site refuses requests from Colab (a 403 error). When that happens the Torvik cell shows a file chooser: open https://barttorvik.com/2027_team_results.csv in your own browser, save the file, and choose it. Download it the same morning you run the notebook, because the snapshot is dated with the day of the run.
4. Let the last cell finish before you close the tab. It checks that today's snapshot and `acc.db` were saved, then flushes and unmounts Google Drive, because a file can show up in the mounted folder a little before it is really in Drive. To keep working after that, run the notebook again from the top.
5. Afterwards, add the new `raw/torvik/torvik_YYYY-MM-DD.csv` and the updated `acc.db` from Drive to the repository.

Do not open the `acc.db` in Drive from two notebooks at the same time. SQLite's locking and Drive's syncing do not work well together (course reference notebook, *Colab File Persistence and Google Drive*).

Run it in the morning, and always from the top. The extract pulls scoreboards from November 1 through *yesterday* (Eastern time), so every game on a saved scoreboard is over. If a scoreboard was saved too early, with a game still to start or in progress, the next run asks ESPN for it again. Do not open a Torvik CSV in Excel and save it again: Excel rewrites records such as `8-0` as dates, and the notebook will reject the file.

Every request names this project in its `User-Agent`, gives up after 30 seconds, and is tried up to three times with a growing pause, following the course reference notebook *Pulling ESPN Data*. If a run still stops partway, run it again from the top: everything already saved is read from disk, and a response is only saved after it passes its shape check.

## The raw folder

Every response is saved under `raw/` on first download and read from disk afterwards. The first full run takes about four minutes; later runs take seconds and only request the new dates and games.

| Folder | In the repository? | Why |
|---|---|---|
| `raw/torvik/torvik_YYYY-MM-DD.csv` | Yes | Each file is one day's ratings, named for the day it was downloaded. A past day cannot be downloaded again, and Question 6 needs every snapshot. |
| `raw/espn/scoreboard/`, `raw/espn/summary/` | No (`.gitignore`) | About 80 MB. The notebook rebuilds it from ESPN on the first run. |

If a game is missing from a past date, delete that date's `raw/espn/scoreboard/scoreboard_YYYYMMDD.json` and run the extract again.

**Snapshots and Question 6.** A snapshot is filed under the Eastern date it was downloaded, and Torvik keeps updating during the day, so a snapshot can already include that day's results. Question 6 must therefore use the newest snapshot dated *strictly before* the game date, never the same day. Our first snapshot is 2026-11-30, so Question 6 can only test games played on 2026-12-01 or later. Every day without a snapshot is a day of games that cannot be tested.

## The name crosswalk

ESPN and Torvik spell schools differently, so every join goes through the crosswalk in section 2, keyed by ESPN team id. In the final data it covers 170 teams: 137 spelled the same in both sources, 23 matched automatically (`State` and `St.` treated alike, punctuation removed), 9 fixed by hand, and 1 with no Torvik rating.

| ESPN id | ESPN name | Torvik name |
|---|---|---|
| 2390 | Miami | Miami FL |
| 41 | UConn | Connecticut |
| 145 | Ole Miss | Mississippi |
| 399 | UAlbany | Albany |
| 44 | American University | American |
| 2352 | Loyola Maryland | Loyola MD |
| 357 | Texas A&M-Corpus Christi | Texas A&M Corpus Chris |
| 2545 | SE Louisiana | Southeastern Louisiana |
| 112358 | Long Island University | LIU |

Adams State (ESPN id 2001) is a Division II school with no Torvik row, so it stays unmatched. Long Island University was at first listed as an unrated Division II school by mistake; it is a Division I team that Torvik lists as `LIU`, so it is now matched by hand and its games against Notre Dame and Louisville count as rated opponents. When a new opponent fails to match, the crosswalk cell stops with an error that names it; add it to `MANUAL_FIXES` or `NO_TORVIK_ROW` in that cell.

## The database

`acc.db` is a SQLite file built by sections 2 and 3 of the notebook. Every table has a primary key and is loaded with `INSERT OR REPLACE`, so running the notebook again replaces rows instead of adding copies, and running it on a later day adds the new games and the new ratings snapshot.

| Table | Primary key | One row per | Main columns |
|---|---|---|---|
| `teams` | `espn_id` | team that appears in our games | `espn_name`, `torvik_name` (NULL if Torvik does not rate the school), `is_acc` |
| `team_crosswalk` | `source`, `source_name` | ESPN or Torvik spelling | `espn_id` |
| `ratings` | `snapshot_date`, `torvik_name` | Division I team per snapshot date | `conf`, `record`, `wins`, `losses`, `adjoe`, `adjde`, `eff_margin`, `barthag`, `barthag_rank`, `adjt`, `sos`, `wab`, `conf_record`, `is_acc` |
| `games` | `game_id` | finished game | `game_date` (Eastern), `start_time_utc`, `home_team_id`, `away_team_id`, `home_score`, `away_score`, `neutral_site`, `periods` |
| `team_games` | `game_id`, `team_id` | team per game | `opponent_id`, `game_date`, `location` (home, away, neutral), `points_for`, `points_against`, `margin`, `won`, the box score totals, `possessions` |
| `player_games` | `game_id`, `athlete_id` | player per game | `team_id`, `athlete_name`, `starter`, `minutes`, `points`, `rebounds`, `assists`, `steals`, `blocks`, `turnovers`, shooting splits |

How the tables join:

- Team ids everywhere (`team_id`, `opponent_id`, `home_team_id`, `away_team_id`) are ESPN ids and join to `teams.espn_id`.
- `ratings` is keyed by Torvik's spelling, so a rating is reached through `teams.torvik_name`. Always pick one `snapshot_date` when joining `ratings`, or every row is repeated once per snapshot.
- `possessions` is each team's own estimate, `FGA - OREB + TO + 0.475 * FTA`. For one number per game, average the two teams' rows. It covers the whole game including overtime; for a pace comparable with Torvik's `adjt`, multiply by `40.0 / (40 + 5 * (periods - 2))`. Points per 100 possessions need no scaling.
- `periods` is 2 for a regulation game and one more for each overtime.

## The API

**Live address:** https://usa7bn.pythonanywhere.com (interactive docs at https://usa7bn.pythonanywhere.com/docs)

The API is a FastAPI app in `api/main.py`, with its packages listed in `api/requirements.txt`, hosted on a free PythonAnywhere account. It answers every request from the `acc.db` uploaded next to `main.py`, so it never contacts Torvik or ESPN, and every value from a request reaches SQL only through `?` placeholders. When the notebook produces a newer `acc.db`, upload it to PythonAnywhere again and reload the site.

| Route | What it returns | Errors |
|---|---|---|
| `/teams` | All 18 ACC teams with record, efficiency margin, average opponent Barthag, unrated opponents, and our label | none |
| `/teams/{team}` | One team's summary and its last five games, with opponent and margin. Accepts the ESPN name, the Torvik name, or the ESPN id, ignoring case | 404 for an unknown team |
| `/games?date=YYYY-MM-DD` | Every game on that Eastern date, with both teams and both scores | 400 for a date in another format |
| `/matchup?a=...&b=...` | Both teams' ratings from the newest snapshot, the favorite (higher Barthag), and the gap between their efficiency margins | 404 for an unknown or unrated team, 400 if `a` and `b` are the same team |
| `/leaders?stat=...` | ACC players ranked per game by `points`, `rebounds`, `assists`, `steals`, or `blocks` (optional `limit`, default 10, and `min_games`, default 5) | 400 for any other stat |

To run it locally from the repository: `pip install -r api/requirements.txt`, then `uvicorn main:app --app-dir api` and open http://127.0.0.1:8000/docs. Run locally, it reads the `acc.db` at the repository root.

## Status

- [x] Sections 0 and 1 of the notebook: setup and extract
- [x] Section 2: transform (ratings, name crosswalk, games with Eastern dates, team_games, player_games)
- [x] Section 3: load into `acc.db`, with the rerun test
- [x] Section 5: decision log (filled in by the transform steps as they run)
- [x] Section 4: the six questions and charts 1 to 3, answered with the final data (Torvik snapshot of 2026-12-17, games through 2026-12-16)
- [x] `api/` and the PythonAnywhere deploy, live at https://usa7bn.pythonanywhere.com. The API answers from `acc.db` alone: a free PythonAnywhere account can only reach an approved list of sites, and ESPN is not on it, so the data is pulled here and the database file is uploaded.
- [x] Chart 4, drawn from the API's JSON (`/leaders?stat=assists`)
- [x] Reflection: all five questions, in section 7 of the notebook
- [x] Presentation video: https://youtu.be/72qhMORyxKM (also in `video/ACC_Reality_Check_presentation.mp4`; slides in `slides/`)

The reflection answers are in section 7 at the end of the notebook. The presentation video is at https://youtu.be/72qhMORyxKM.
