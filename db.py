import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "tracker.db"


@contextmanager
def db_session(db_path: Path = DB_PATH) -> Generator[sqlite3.Connection]:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init_db(db_path: Path = DB_PATH) -> None:
    with db_session(db_path) as conn:
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS players (
                puuid TEXT PRIMARY KEY,
                game_name TEXT NOT NULL,
                tag_line TEXT NOT NULL,
                region TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS matches (
                match_id TEXT PRIMARY KEY,
                queue_id INTEGER NOT NULL,
                game_creation INTEGER NOT NULL,
                game_duration INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS participants (
                match_id TEXT NOT NULL,
                puuid TEXT NOT NULL,
                champion_name TEXT NOT NULL,
                role TEXT,
                team_id INTEGER NOT NULL,
                win INTEGER NOT NULL CHECK (win IN (0, 1)),
                kills INTEGER NOT NULL,
                deaths INTEGER NOT NULL,
                assists INTEGER NOT NULL,
                cs INTEGER NOT NULL,
                gold_earned INTEGER NOT NULL,
                PRIMARY KEY (match_id, puuid),
                FOREIGN KEY (match_id) REFERENCES matches(match_id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_participants_puuid
                ON participants(puuid);
            CREATE INDEX IF NOT EXISTS idx_matches_creation
                ON matches(game_creation DESC);
            """
        )


def save_player(
    puuid: str,
    game_name: str,
    tag_line: str,
    region: str,
    conn: sqlite3.Connection | None = None,
) -> None:
    if conn is None:
        with db_session() as own_conn:
            save_player(puuid, game_name, tag_line, region, conn=own_conn)
        return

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


def save_match(match_data: dict, conn: sqlite3.Connection | None = None) -> bool:
    if conn is None:
        with db_session() as own_conn:
            return save_match(match_data, conn=own_conn)

    match_id = match_data["metadata"]["matchId"]
    info = match_data["info"]

    cursor = conn.execute(
        """
        INSERT INTO matches (match_id, queue_id, game_creation, game_duration)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(match_id) DO NOTHING;
        """,
        (match_id, info["queueId"], info["gameCreation"], info["gameDuration"]),
    )
    if cursor.rowcount == 0:
        return False

    participants = [
        (
            match_id,
            p["puuid"],
            p["championName"],
            p.get("teamPosition") or None,
            p["teamId"],
            int(p["win"]),
            p["kills"],
            p["deaths"],
            p["assists"],
            p.get("totalMinionsKilled", 0) + p.get("neutralMinionsKilled", 0),
            p["goldEarned"],
        )
        for p in info["participants"]
    ]

    conn.executemany(
        """
        INSERT INTO participants (
            match_id, puuid, champion_name, role, team_id, win,
            kills, deaths, assists, cs, gold_earned
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """,
        participants,
    )
    return True

def get_existing_match_ids(
    match_ids: list[str], conn: sqlite3.Connection | None = None
) -> set[str]:
    if not match_ids:
        return set()
    if conn is None:
        with db_session() as own_conn:
            return get_existing_match_ids(match_ids, conn=own_conn)

    placeholders = ",".join("?" for _ in match_ids)
    rows = conn.execute(
        f"SELECT match_id FROM matches WHERE match_id IN ({placeholders});",
        match_ids,
    ).fetchall()
    return {row["match_id"] for row in rows}


if __name__ == "__main__":
    init_db()
