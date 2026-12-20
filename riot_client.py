import json
import logging
import os
import time
from pathlib import Path
from urllib.parse import quote

import requests
from dotenv import load_dotenv

log = logging.getLogger(__name__)

load_dotenv()

REGION = os.getenv("RIOT_REGION") or "europe"
API_KEY = os.getenv("RIOT_API_KEY")
if not API_KEY:
    raise ValueError("Missing RIOT_API_KEY in .env")

BASE_URL = f"https://{REGION}.api.riotgames.com"
HEADERS = {"X-Riot-Token": API_KEY}


def riot_get(url: str, params: dict | None = None, max_retries: int = 5):
    for attempt in range(max_retries):
        try:
            res = requests.get(url, headers=HEADERS, params=params, timeout=10)
        except requests.RequestException as e:
            log.error("Request failed for %s: %s", url, e)
            raise

        if res.status_code == 429 and attempt < max_retries - 1:
            retry_after = (res.headers.get("Retry-After") or "").strip()
            wait = int(retry_after) + 1 if retry_after.isdigit() else 2**attempt
            limit_type = res.headers.get("X-Rate-Limit-Type", "unknown")
            log.warning("Rate limited (%s), sleeping %ss", limit_type, wait)
            time.sleep(wait)
            continue

        if res.status_code == 503 and attempt < max_retries - 1:
            wait = 2**attempt
            log.warning("Riot returned 503, retrying in %ss", wait)
            time.sleep(wait)
            continue

        if not res.ok:
            log.error("%s %s: %s", res.status_code, res.url, res.text)
            res.raise_for_status()

        return res.json()

    raise RuntimeError(f"Gave up on {url} after {max_retries} attempts")


def get_puuid(game_name: str, tag_line: str) -> str:
    name = quote(game_name, safe="")
    tag = quote(tag_line, safe="")
    url = f"{BASE_URL}/riot/account/v1/accounts/by-riot-id/{name}/{tag}"
    return riot_get(url)["puuid"]


def get_match_ids(
    puuid: str,
    start: int = 0,
    count: int = 20,
    queue: int | None = None,
) -> list[str]:
    url = f"{BASE_URL}/lol/match/v5/matches/by-puuid/{puuid}/ids"
    params = {"start": start, "count": count}
    if queue is not None:
        params["queue"] = queue
    return riot_get(url, params=params)


def get_match(match_id: str) -> dict:
    return riot_get(f"{BASE_URL}/lol/match/v5/matches/{match_id}")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    game_name = os.getenv("RIOT_GAME_NAME")
    tag_line = os.getenv("RIOT_TAG_LINE")
    if not game_name or not tag_line:
        raise SystemExit("Set RIOT_GAME_NAME and RIOT_TAG_LINE in .env")

    puuid = get_puuid(game_name, tag_line)
    match_ids = get_match_ids(puuid, count=5)
    if not match_ids:
        raise SystemExit(f"No matches found for {game_name}#{tag_line}")

    log.info("PUUID: %s", puuid)
    log.info("Recent matches: %s", match_ids)

    match = get_match(match_ids[0])
    out = Path(__file__).resolve().parent / "sample_match.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(match, f, indent=2, ensure_ascii=False)

    info = match["info"]
    me = next((p for p in info["participants"] if p["puuid"] == puuid), None)
    if not me:
        log.warning("Player %s not in match %s", puuid, match_ids[0])
        return

    result = "W" if me["win"] else "L"
    cs = me.get("totalMinionsKilled", 0) + me.get("neutralMinionsKilled", 0)
    dur = info["gameDuration"]
    print(
        f"{result} | {me['championName']} | "
        f"{me['kills']}/{me['deaths']}/{me['assists']} | "
        f"{cs} CS | {dur // 60}:{dur % 60:02d} | queue {info['queueId']}"
    )


if __name__ == "__main__":
    main()
