import argparse
import logging
import os
import time

import requests
from dotenv import load_dotenv

from db import (
    db_session,
    get_existing_match_ids,
    init_db,
    save_match,
    save_player,
)
from riot_client import REGION, get_match, get_match_ids, get_puuid

log = logging.getLogger(__name__)


def fetch_match_ids(
    puuid: str, total: int, queue: int | None = None
) -> list[str]:
    ids: list[str] = []
    start = 0

    while len(ids) < total:
        batch_size = min(100, total - len(ids))
        batch = get_match_ids(puuid, start=start, count=batch_size, queue=queue)
        if not batch:
            break
        ids.extend(batch)
        start += len(batch)
        if len(batch) < batch_size:
            break

    return list(dict.fromkeys(ids))


def print_summary(puuid: str, min_games: int = 2) -> None:
    with db_session() as conn:
        total = conn.execute(
            "SELECT COUNT(*) FROM participants WHERE puuid = ?;", (puuid,)
        ).fetchone()[0]
        rows = conn.execute(
            """
            SELECT
                champion_name,
                COUNT(*) AS games,
                SUM(win) AS wins,
                ROUND(AVG(win) * 100.0, 1) AS wr,
                ROUND(AVG(kills), 1) AS k,
                ROUND(AVG(deaths), 1) AS d,
                ROUND(AVG(assists), 1) AS a
            FROM participants
            WHERE puuid = ?
            GROUP BY champion_name
            HAVING games >= ?
            ORDER BY games DESC, wr DESC
            LIMIT 10;
            """,
            (puuid, min_games),
        ).fetchall()

    print(f"\nTotal games in DB: {total}")
    if not rows:
        print(f"No champion with >= {min_games} games yet.")
        return

    print(f"Top champions (min {min_games} games):")
    for r in rows:
        print(
            f"  {r['champion_name']:<14} {r['wins']:>2}/{r['games']:<2} "
            f"({r['wr']:>5}%) | {r['k']}/{r['d']}/{r['a']}"
        )


def sync(count: int, queue: int | None) -> None:
    load_dotenv()
    game_name = os.getenv("RIOT_GAME_NAME")
    tag_line = os.getenv("RIOT_TAG_LINE")
    if not game_name or not tag_line:
        raise SystemExit("Set RIOT_GAME_NAME and RIOT_TAG_LINE in .env")

    init_db()
    puuid = get_puuid(game_name, tag_line)
    save_player(puuid, game_name, tag_line, REGION)

    match_ids = fetch_match_ids(puuid, count, queue=queue)
    if not match_ids:
        log.info("No matches found.")
        return

    existing = get_existing_match_ids(match_ids)
    new_ids = [mid for mid in match_ids if mid not in existing]
    log.info(
        "%d found, %d already saved, %d to fetch",
        len(match_ids),
        len(existing),
        len(new_ids),
    )

    added = 0
    for i, match_id in enumerate(new_ids, 1):
        try:
            match = get_match(match_id)
        except requests.HTTPError as e:
            status = e.response.status_code if e.response is not None else None
            if status in (401, 403):
                raise SystemExit(
                    "API key rejected (401/403). Regenerate it and update .env."
                ) from e
            log.warning(
                "[%d/%d] Skipping %s (HTTP %s)", i, len(new_ids), match_id, status
            )
            continue

        if save_match(match):
            added += 1
            log.info("[%d/%d] Saved %s", i, len(new_ids), match_id)
        time.sleep(0.1)

    log.info("Done. Added %d new matches.", added)
    print_summary(puuid)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=50)
    parser.add_argument(
        "--queue", type=int, default=None, help="e.g. 420 ranked solo, 450 aram"
    )
    args = parser.parse_args()
    if args.count < 1:
        parser.error("--count must be at least 1")

    sync(args.count, args.queue)


if __name__ == "__main__":
    main()
