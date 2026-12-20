import json
import logging
import os
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote

import requests
from dotenv import load_dotenv

logger = logging.getLogger(__name__)

load_dotenv()

REGION = os.getenv("RIOT_REGION") or "europe"
API_KEY = os.getenv("RIOT_API_KEY")

if not API_KEY:
    raise ValueError("RIOT_API_KEY not found in env")

BASE_URL = f"https://{REGION}.api.riotgames.com"
HEADERS = {"X-Riot-Token": API_KEY}
TIMEOUT_SECONDS = 10


def riot_get(
    url: str, params: dict[str, Any] | None = None, max_retries: int = 5
) -> Any:
    """Make an HTTP GET request to the Riot Games API with retry and error handling."""
    for attempt in range(max_retries):
        try:
            response = requests.get(
                url, headers=HEADERS, params=params, timeout=TIMEOUT_SECONDS
            )

            if response.status_code == 429 and attempt < max_retries - 1:
                retry_after_raw = response.headers.get("Retry-After")
                if retry_after_raw and retry_after_raw.strip().isdigit():
                    wait_seconds = int(retry_after_raw.strip()) + 1
                else:
                    wait_seconds = 2 ** attempt
                limit_type = response.headers.get("X-Rate-Limit-Type", "unknown")
                logger.warning(
                    "Rate limited (429, type=%s). Sleeping %ss (%s/%s)...",
                    limit_type,
                    wait_seconds,
                    attempt + 1,
                    max_retries,
                )
                time.sleep(wait_seconds)
                continue

            if response.status_code == 503 and attempt < max_retries - 1:
                wait_seconds = 2 ** attempt
                logger.warning(
                    "Riot API unavailable (503). Retrying in %ss...", wait_seconds
                )
                time.sleep(wait_seconds)
                continue

            response.raise_for_status()
            return response.json()

        except requests.exceptions.HTTPError as e:
            if e.response is not None:
                logger.error("HTTP error occurred: %s for %s", e, e.response.url)
                logger.error("Response body: %s", e.response.text)
            else:
                logger.error("HTTP error occurred: %s", e)
            raise
        except requests.exceptions.RequestException as e:
            logger.error("Network or connection error occurred: %s", e)
            raise

    raise RuntimeError(f"Gave up after {max_retries} retries for {url}")


def get_puuid(game_name: str, tag_line: str) -> str:
    """Retrieve the account PUUID given a game name and tag line."""
    encoded_name = quote(game_name, safe="")
    encoded_tag = quote(tag_line, safe="")
    url = f"{BASE_URL}/riot/account/v1/accounts/by-riot-id/{encoded_name}/{encoded_tag}"
    data = riot_get(url)
    return data["puuid"]


def get_match_ids(
    puuid: str,
    start: int = 0,
    count: int = 20,
    queue: int | None = None,
) -> list[str]:
    """Retrieve a list of recent match IDs for a given PUUID."""
    url = f"{BASE_URL}/lol/match/v5/matches/by-puuid/{puuid}/ids"
    params: dict[str, int] = {"start": start, "count": count}
    if queue is not None:
        params["queue"] = queue
    return riot_get(url, params=params)


def get_match(match_id: str) -> dict[str, Any]:
    """Retrieve details for a specific match ID."""
    url = f"{BASE_URL}/lol/match/v5/matches/{match_id}"
    return riot_get(url)


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    game_name = os.getenv("RIOT_GAME_NAME")
    tag_line = os.getenv("RIOT_TAG_LINE")

    if not game_name or not tag_line:
        raise SystemExit(
            "RIOT_GAME_NAME or RIOT_TAG_LINE not found in env."
        )

    logger.info("Fetching PUUID for %s#%s...", game_name, tag_line)
    puuid = get_puuid(game_name, tag_line)
    logger.info("PUUID: %s", puuid)

    match_ids = get_match_ids(puuid, count=5)
    logger.info("Match IDs fetched: %s", match_ids)

    if not match_ids:
        raise SystemExit("Error: No match IDs found for the given PUUID.")

    latest_match_id = match_ids[0]
    latest_match = get_match(latest_match_id)

    output_path = Path(__file__).resolve().parent / "sample_match.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(latest_match, f, indent=2, ensure_ascii=False)
    logger.info("Match details saved to %s", output_path)

    info = latest_match.get("info", {})
    participants = info.get("participants", [])

    me = next((p for p in participants if p.get("puuid") == puuid), None)
    if not me:
        logger.warning(
            "Could not find participant with PUUID %s in the latest match.", puuid
        )
        return

    result = "WIN" if me.get("win") else "LOSS"
    cs = me.get("totalMinionsKilled", 0) + me.get("neutralMinionsKilled", 0)
    game_duration = info.get("gameDuration", 0)

    print(
        f"\n--- Latest Match Summary ({info.get('queueId', 'Unknown Queue')}) ---\n"
        f"Result: {result} | Champion: {me.get('championName', 'Unknown')}\n"
        f"KDA: {me.get('kills', 0)}/{me.get('deaths', 0)}/{me.get('assists', 0)} | "
        f"CS: {cs} | Duration: {game_duration // 60}m {game_duration % 60:02d}s"
    )


if __name__ == "__main__":
    main()