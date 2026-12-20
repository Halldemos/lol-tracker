import json
import os
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "tracker.db"


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # read columns by name (like a dict)
    conn.execute("PRAGMA foreign_keys = ON;")  # SQLite disables this by default
    return conn


def init_db() -> None:
    conn = get_connection()
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS players (
                puuid      TEXT PRIMARY KEY,
                game_name  TEXT NOT NULL,
                tag_line   TEXT NOT NULL,
                region     TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS matches (
                match_id       TEXT PRIMARY KEY,
                queue_id       INTEGER NOT NULL,
                game_creation  INTEGER NOT NULL,
                game_duration  INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS participants (
                match_id       TEXT NOT NULL,
                puuid          TEXT NOT NULL,
                champion_name  TEXT NOT NULL,
                role           TEXT,
                win            INTEGER NOT NULL,
                kills          INTEGER NOT NULL,
                deaths         INTEGER NOT NULL,
                assists        INTEGER NOT NULL,
                cs             INTEGER NOT NULL,
                gold_earned    INTEGER NOT NULL,
                PRIMARY KEY (match_id, puuid),
                FOREIGN KEY (match_id) REFERENCES matches(match_id)
            );
            """
        )
    finally:
        conn.close()


def save_player(puuid: str, game_name: str, tag_line: str, region: str) -> None:
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO players (puuid, game_name, tag_line, region)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(puuid) DO UPDATE SET
                    game_name = excluded.game_name,
                    tag_line = excluded.tag_line,
                    region = excluded.region;
                """,
                (puuid, game_name, tag_line, region),
            )
    finally:
        conn.close()


def save_match(match_data: dict) -> bool:
    """Save a MATCH-V5 payload. Returns True if newly inserted, False if duplicate."""
    match_id = match_data["metadata"]["matchId"]
    info = match_data["info"]

    participant_rows = [
        (
            match_id,
            p["puuid"],
            p["championName"],
            p.get("teamPosition") or None,
            int(p["win"]),
            p["kills"],
            p["deaths"],
            p["assists"],
            p.get("totalMinionsKilled", 0) + p.get("neutralMinionsKilled", 0),
            p["goldEarned"],
        )
        for p in info["participants"]
    ]

    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                """
                INSERT OR IGNORE INTO matches (match_id, queue_id, game_creation, game_duration)
                VALUES (?, ?, ?, ?);
                """,
                (
                    match_id,
                    info["queueId"],
                    info["gameCreation"],
                    info["gameDuration"],
                ),
            )

            if cursor.rowcount == 0:
                return False

            conn.executemany(
                """
                INSERT OR IGNORE INTO participants (
                    match_id, puuid, champion_name, role, win,
                    kills, deaths, assists, cs, gold_earned
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                participant_rows,
            )
            return True
    finally:
        conn.close()


if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv()

    init_db()
    print(f"Database ready at {DB_PATH}")

    sample_path = Path(__file__).resolve().parent / "sample_match.json"
    with open(sample_path, "r", encoding="utf-8") as f:
        sample_match = json.load(f)

    # Save twice to prove duplicates are safely ignored
    print("First insert (expect True):", save_match(sample_match))
    print("Second insert (expect False):", save_match(sample_match))

    # Save your player row from .env without hardcoding your Riot ID
    game_name = os.getenv("RIOT_GAME_NAME")
    tag_line = os.getenv("RIOT_TAG_LINE")
    region = os.getenv("RIOT_REGION") or "europe"
    if game_name and tag_line:
        me = next(
            (
                p
                for p in sample_match["info"]["participants"]
                if (p.get("riotIdGameName") or "").lower() == game_name.lower()
                and (p.get("riotIdTagline") or "").lower() == tag_line.lower()
            ),
            None,
        )
        if me:
            save_player(me["puuid"], game_name, tag_line, region)
            print(f"Saved player: {game_name}#{tag_line}")

    # Verify what's stored in tracker.db
    conn = get_connection()
    try:
        player_count = conn.execute("SELECT COUNT(*) FROM players;").fetchone()[0]
        match_count = conn.execute("SELECT COUNT(*) FROM matches;").fetchone()[0]
        participant_count = conn.execute("SELECT COUNT(*) FROM participants;").fetchone()[0]
        print(
            f"Rows -> players: {player_count}, matches: {match_count}, "
            f"participants: {participant_count}"
        )

        print("\nSaved scoreboard:")
        rows = conn.execute(
            """
            SELECT champion_name, role, win, kills, deaths, assists, cs
            FROM participants
            ORDER BY win DESC, kills DESC;
            """
        ).fetchall()
        for r in rows:
            result = "WIN " if r["win"] else "LOSS"
            role = r["role"] or "NONE"
            print(
                f"  {result} | {role:<7} | {r['champion_name']:<14} | "
                f"{r['kills']}/{r['deaths']}/{r['assists']} | {r['cs']} CS"
            )
    finally:
        conn.close()
