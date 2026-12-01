# ds_final_capstone

DS2002 Fall 2026 capstone: **ACC Reality Check**. Which ACC men's basketball teams are as good as their records, and which built their records on easy opponents?

**Team members:** Andrew, Ayan, Holden, Parker

## Sources

| Source | Address | Pulled |
|---|---|---|
| Bart Torvik team ratings (CSV) | https://barttorvik.com/2027_team_results.csv | One snapshot per day the pipeline runs. Snapshots so far: 2026-11-30 (downloaded 7:28 pm ET) |
| ESPN scoreboard (JSON) | https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?groups=2&dates=YYYYMMDD&limit=200 | Every date from 2026-11-01 through 2026-11-29 |
| ESPN game summary (JSON) | https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary?event=GAME_ID | One per finished game (145 as of 2026-11-30) |

## How to run the notebook

**On a laptop**

1. `pip install pandas requests jupyter`
2. `git pull` right before you run, so you have every ratings snapshot the team has saved. If `raw/torvik/` already has a file for today, keep it; the notebook reads it instead of downloading again.
3. Open `ACC_Reality_Check.ipynb` from the repository folder and run every cell from the top.
4. Commit and push the new file in `raw/torvik/`.

**In Google Colab**

1. Before every run, copy any files in the repository's `raw/torvik/` that are not yet in `MyDrive/ds_final_capstone/raw/torvik/` (create the folder the first time), so Drive has every snapshot the team has saved.
2. Open the notebook in Colab and run every cell from the top. The first cell mounts Google Drive and works in `MyDrive/ds_final_capstone/`, because Colab deletes its own files when the session ends. Check that the "snapshot dates" line under the inventory cell lists the same dates as the repository's `raw/torvik/`.
3. Torvik's site refuses requests from Colab (a 403 error). When that happens the Torvik cell shows a file chooser: open https://barttorvik.com/2027_team_results.csv in your own browser, save the file, and choose it. Download it the same morning you run the notebook, because the snapshot is dated with the day of the run.
4. Afterwards, add the new `raw/torvik/torvik_YYYY-MM-DD.csv` from Drive to the repository.

Run it in the morning, and always from the top. The extract pulls scoreboards from November 1 through *yesterday* (Eastern time), so every game on a saved scoreboard is over. If a scoreboard was saved too early, with a game still to start or in progress, the next run asks ESPN for it again. Do not open a Torvik CSV in Excel and save it again: Excel rewrites records such as `8-0` as dates, and the notebook will reject the file.

## The raw folder

Every response is saved under `raw/` on first download and read from disk afterwards. The first full run takes about four minutes; later runs take seconds and only request the new dates and games.

| Folder | In the repository? | Why |
|---|---|---|
| `raw/torvik/torvik_YYYY-MM-DD.csv` | Yes | Each file is one day's ratings, named for the day it was downloaded. A past day cannot be downloaded again, and Question 6 needs every snapshot. |
| `raw/espn/scoreboard/`, `raw/espn/summary/` | No (`.gitignore`) | About 75 MB. The notebook rebuilds it from ESPN on the first run. |

If a game is missing from a past date, delete that date's `raw/espn/scoreboard/scoreboard_YYYYMMDD.json` and run the extract again.

**Snapshots and Question 6.** A snapshot is filed under the Eastern date it was downloaded, and Torvik keeps updating during the day, so a snapshot can already include that day's results. Question 6 must therefore use the newest snapshot dated *strictly before* the game date, never the same day. Our first snapshot is 2026-11-30, so Question 6 can only test games played on 2026-12-01 or later. Every day without a snapshot is a day of games that cannot be tested.

## The name crosswalk

ESPN and Torvik spell schools differently, so every join goes through the crosswalk in section 2, keyed by ESPN team id. As of 2026-11-30 it covers 145 teams: 118 spelled the same in both sources, 19 matched automatically (`State` and `St.` treated alike, punctuation removed), 7 fixed by hand, and 1 with no Torvik rating.

| ESPN id | ESPN name | Torvik name |
|---|---|---|
| 2390 | Miami | Miami FL |
| 41 | UConn | Connecticut |
| 145 | Ole Miss | Mississippi |
| 399 | UAlbany | Albany |
| 44 | American University | American |
| 2352 | Loyola Maryland | Loyola MD |
| 357 | Texas A&M-Corpus Christi | Texas A&M Corpus Chris |

Adams State (ESPN id 2001) is a Division II school with no Torvik row, so it stays unmatched. When a new opponent fails to match, the crosswalk cell stops with an error that names it; add it to `MANUAL_FIXES` or `NO_TORVIK_ROW` in that cell.

## Status

- [x] Sections 0 and 1 of the notebook: setup and extract
- [x] Section 2, first part: the ratings table and the name crosswalk
- [ ] Section 2, the rest: games with Eastern dates, team_games, player_games
- [ ] Section 3: load into `acc.db`
- [ ] Section 4: the six questions and charts 1 to 3
- [ ] `api/` and the PythonAnywhere deploy, chart 4
- [ ] Decision log (started in section 5), reflection, presentation video

Tables, the live API address and routes, the reflection, and the video link will be added here as each part is finished.
