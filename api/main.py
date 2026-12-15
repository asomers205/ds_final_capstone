"""ACC Reality Check API.

A FastAPI app that answers every request from acc.db alone, so it never contacts
Torvik or ESPN. On PythonAnywhere, upload acc.db into the same folder as this file.
When running from the repository, it falls back to the acc.db at the repository root.

Every value that comes from a request reaches SQL only through ? placeholders.
"""

import sqlite3
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import RedirectResponse

HERE = Path(__file__).resolve().parent
DB_CANDIDATES = [HERE / "acc.db", HERE.parent / "acc.db"]

app = FastAPI(
    title="ACC Reality Check API",
    description=(
        "Which ACC men's basketball teams are as good as their records? "
        "Built from Bart Torvik's ratings and ESPN game data, served from acc.db."
    ),
    version="1.0",
)


def get_conn():
    """Open acc.db read-only. Fail loudly if the file is missing."""
    for path in DB_CANDIDATES:
        if path.exists():
            conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
            conn.row_factory = sqlite3.Row
            return conn
    raise HTTPException(status_code=500, detail="acc.db not found next to main.py")


def query(sql, params=()):
    conn = get_conn()
    try:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


LATEST_SNAPSHOT = "(SELECT MAX(snapshot_date) FROM ratings)"


def find_team(name, acc_only=False):
    """Resolve a team from its ESPN name, Torvik name or ESPN id, ignoring case."""
    sql = """
        SELECT t.espn_id, t.espn_name, t.torvik_name, t.is_acc
        FROM teams AS t
        WHERE t.espn_id IN (
            SELECT espn_id FROM team_crosswalk WHERE LOWER(source_name) = LOWER(?)
            UNION
            SELECT espn_id FROM teams WHERE LOWER(espn_name) = LOWER(?)
            UNION
            SELECT espn_id FROM teams WHERE CAST(espn_id AS TEXT) = ?
        )
    """
    if acc_only:
        sql += " AND t.is_acc = 1"
    rows = query(sql, (name.strip(), name.strip(), name.strip()))
    if not rows:
        scope = "ACC team" if acc_only else "team"
        raise HTTPException(status_code=404, detail=f"Unknown {scope}: {name!r}")
    if len(rows) > 1:
        raise HTTPException(
            status_code=400,
            detail=f"{name!r} matches more than one team: {[r['espn_name'] for r in rows]}",
        )
    return rows[0]


def team_label(wins, losses, eff_margin, avg_opp_barthag):
    """Our short label for a team, from its record, efficiency margin and schedule.

    A schedule is "soft" when the opponents' average Barthag is below 0.5, that is,
    weaker than an average Division I team.
    """
    games = wins + losses
    win_pct = wins / games if games else 0
    soft = avg_opp_barthag is not None and avg_opp_barthag < 0.5
    if losses == 0:
        return "Unbeaten against a soft schedule" if soft else "Unbeaten against real opponents"
    if win_pct >= 0.75 and soft:
        return "Winning record built on a soft schedule"
    if win_pct >= 0.75:
        return "Earned record"
    if eff_margin is not None and eff_margin >= 20:
        return "Better than its record"
    if eff_margin is not None and eff_margin < 5:
        return "Struggling"
    return "Middle of the pack"


TEAM_SUMMARY_SQL = f"""
    WITH records AS (
        SELECT tg.team_id,
               COUNT(*) AS games,
               SUM(tg.won) AS wins,
               COUNT(*) - SUM(tg.won) AS losses,
               ROUND(AVG(tg.margin), 1) AS avg_margin
        FROM team_games AS tg
        GROUP BY tg.team_id
    ),
    schedule AS (
        SELECT tg.team_id,
               ROUND(AVG(r.barthag), 4) AS avg_opp_barthag,
               COUNT(*) - COUNT(r.barthag) AS unrated_opponents
        FROM team_games AS tg
        LEFT JOIN teams AS o ON o.espn_id = tg.opponent_id
        LEFT JOIN ratings AS r
               ON r.torvik_name = o.torvik_name
              AND r.snapshot_date = {LATEST_SNAPSHOT}
        GROUP BY tg.team_id
    )
    SELECT t.espn_id, t.espn_name AS team, t.torvik_name,
           rec.games, rec.wins, rec.losses, rec.avg_margin,
           ROUND(r.eff_margin, 2) AS eff_margin,
           ROUND(r.adjoe, 2) AS adjoe, ROUND(r.adjde, 2) AS adjde,
           ROUND(r.barthag, 4) AS barthag, r.barthag_rank,
           r.record AS torvik_record,
           s.avg_opp_barthag, s.unrated_opponents,
           ROUND(r.sos, 4) AS torvik_sos,
           r.snapshot_date
    FROM teams AS t
    JOIN records AS rec ON rec.team_id = t.espn_id
    JOIN schedule AS s ON s.team_id = t.espn_id
    LEFT JOIN ratings AS r
           ON r.torvik_name = t.torvik_name
          AND r.snapshot_date = {LATEST_SNAPSHOT}
    WHERE t.is_acc = 1
"""


def summarize(row):
    row["record"] = f"{row['wins']}-{row['losses']}"
    row["label"] = team_label(row["wins"], row["losses"], row["eff_margin"], row["avg_opp_barthag"])
    return row


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse(url="/docs")


@app.get("/teams", summary="All 18 ACC teams")
def list_teams():
    """Every ACC team with its record from our games, Torvik's efficiency margin,
    the average Barthag of its opponents so far, and our label."""
    rows = query(TEAM_SUMMARY_SQL + " ORDER BY rec.wins * 1.0 / rec.games DESC, r.eff_margin DESC")
    return {"count": len(rows), "teams": [summarize(r) for r in rows]}


@app.get("/teams/{team}", summary="One ACC team and its last five games")
def get_team(team: str):
    """One team's summary and its last five games. Accepts the ESPN name, the Torvik
    name or the ESPN id, ignoring case. An unknown team returns 404."""
    found = find_team(team, acc_only=True)
    summary = query(TEAM_SUMMARY_SQL + " AND t.espn_id = ?", (found["espn_id"],))
    if not summary:
        raise HTTPException(status_code=404, detail=f"No games found for {found['espn_name']}")
    last_five = query(
        """
        SELECT tg.game_id, tg.game_date, o.espn_name AS opponent, tg.location,
               tg.points_for, tg.points_against, tg.margin,
               CASE WHEN tg.won = 1 THEN 'W' ELSE 'L' END AS result
        FROM team_games AS tg
        JOIN teams AS o ON o.espn_id = tg.opponent_id
        WHERE tg.team_id = ?
        ORDER BY tg.game_date DESC, tg.game_id DESC
        LIMIT 5
        """,
        (found["espn_id"],),
    )
    return {**summarize(summary[0]), "last_five_games": last_five}


@app.get("/games", summary="Every game on one Eastern date")
def games_on_date(date: str = Query(..., description="Eastern date, YYYY-MM-DD")):
    """Every game in the database on that Eastern date, with both teams and both scores.
    A date in any other format returns 400."""
    try:
        day = datetime.strptime(date, "%Y-%m-%d").date().isoformat()
    except ValueError:
        raise HTTPException(status_code=400, detail="date must be written as YYYY-MM-DD")
    rows = query(
        """
        SELECT g.game_id, g.game_date, g.start_time_utc,
               h.espn_name AS home_team, g.home_score,
               a.espn_name AS away_team, g.away_score,
               g.neutral_site, g.periods,
               CASE WHEN g.home_score > g.away_score THEN h.espn_name ELSE a.espn_name END AS winner
        FROM games AS g
        JOIN teams AS h ON h.espn_id = g.home_team_id
        JOIN teams AS a ON a.espn_id = g.away_team_id
        WHERE g.game_date = ?
        ORDER BY g.start_time_utc, g.game_id
        """,
        (day,),
    )
    return {"date": day, "count": len(rows), "games": rows}


def current_rating(team):
    found = find_team(team)
    if found["torvik_name"] is None:
        raise HTTPException(status_code=404, detail=f"{found['espn_name']} has no Torvik rating")
    rows = query(
        f"""
        SELECT snapshot_date, torvik_name, conf, record,
               ROUND(barthag, 4) AS barthag, barthag_rank,
               ROUND(adjoe, 2) AS adjoe, ROUND(adjde, 2) AS adjde,
               ROUND(eff_margin, 2) AS eff_margin, ROUND(adjt, 2) AS adjt
        FROM ratings
        WHERE torvik_name = ? AND snapshot_date = {LATEST_SNAPSHOT}
        """,
        (found["torvik_name"],),
    )
    if not rows:
        raise HTTPException(status_code=404, detail=f"No current rating for {found['espn_name']}")
    return {"team": found["espn_name"], **rows[0]}


@app.get("/matchup", summary="Compare two teams' current ratings")
def matchup(a: str = Query(..., description="First team"), b: str = Query(..., description="Second team")):
    """Both teams' ratings from the newest snapshot, the favorite (the higher Barthag),
    and the gap between their efficiency margins. Any rated team works, not only the ACC."""
    team_a, team_b = current_rating(a), current_rating(b)
    if team_a["torvik_name"] == team_b["torvik_name"]:
        raise HTTPException(status_code=400, detail="a and b must be two different teams")
    if team_a["barthag"] == team_b["barthag"]:
        favorite = None
    else:
        favorite = team_a["team"] if team_a["barthag"] > team_b["barthag"] else team_b["team"]
    return {
        "snapshot_date": team_a["snapshot_date"],
        "a": team_a,
        "b": team_b,
        "favorite": favorite,
        "eff_margin_gap": round(abs(team_a["eff_margin"] - team_b["eff_margin"]), 2),
    }


# Allowed stats -> player_games column. The column name comes from this dictionary,
# never from the request, so it is safe to place in the SQL text.
LEADER_STATS = {
    "points": "points",
    "rebounds": "rebounds",
    "assists": "assists",
    "steals": "steals",
    "blocks": "blocks",
}


@app.get("/leaders", summary="ACC players ranked by a per-game stat")
def leaders(
    stat: str = Query(..., description="points, rebounds, assists, steals or blocks"),
    limit: int = Query(10, ge=1, le=100, description="How many players to return"),
    min_games: int = Query(5, ge=1, description="Only players with at least this many games"),
):
    """ACC players ranked by points, rebounds, assists, steals or blocks per game.
    Any other stat returns 400."""
    column = LEADER_STATS.get(stat.strip().lower())
    if column is None:
        raise HTTPException(
            status_code=400,
            detail=f"stat must be one of: {', '.join(LEADER_STATS)}",
        )
    rows = query(
        f"""
        SELECT pg.athlete_name AS player, t.espn_name AS team,
               COUNT(*) AS games,
               SUM(pg.{column}) AS total,
               ROUND(AVG(pg.{column}), 2) AS per_game
        FROM player_games AS pg
        JOIN teams AS t ON t.espn_id = pg.team_id
        WHERE t.is_acc = 1
        GROUP BY pg.athlete_id, pg.athlete_name, t.espn_name
        HAVING COUNT(*) >= ?
        ORDER BY per_game DESC, total DESC, player
        LIMIT ?
        """,
        (min_games, limit),
    )
    for rank, row in enumerate(rows, start=1):
        row["rank"] = rank
    return {"stat": column, "min_games": min_games, "count": len(rows), "leaders": rows}
