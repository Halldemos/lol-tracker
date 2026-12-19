import json
import os
from urllib.parse import quote

import requests
from dotenv import load_dotenv

load_dotenv()
REGION = os.getenv("RIOT_REGION") or "europe"
if not REGION:
    raise ValueError("RIOT_REGION not found in environment variables")
API_KEY = os.getenv("RIOT_API_KEY")
if not API_KEY:
    raise ValueError("RIOT_API_KEY not found in environment variables")

BASE_URL = f"https://{REGION}.api.riotgames.com"
HEADER = {"X-Riot-Token": API_KEY}

def riot_get(url: str, params: dict | None = None) -> dict:
    response = requests.get(url, headers=HEADER, params=params, timeout=10)
    if response.status_code != 200:
        print(f"HTTP: {response.status_code} for {response.url}")
        print(response.text)
        response.raise_for_status()
    return response.json()

def get_puuid(game_name: str, tag_line: str) -> str:
    encoded_name = quote(game_name, safe="")
    encoded_tag = quote(tag_line, safe="")
    url = f"{BASE_URL}/riot/account/v1/accounts/by-riot-id/{encoded_name}/{encoded_tag}"
    data = riot_get(url)
    return data["puuid"]

def get_match_ids(puuid: str, count: int = 20) -> list[str]:
    url = f"{BASE_URL}/lol/match/v5/matches/by-puuid/{puuid}/ids"
    return riot_get(url, params={"start": 0, "count": count})

def get_match(match_id: str) -> dict:
    url = f"{BASE_URL}/lol/match/v5/matches/{match_id}"
    return riot_get(url)

if __name__ == "__main__":
    GAME_NAME = os.getenv("RIOT_GAME_NAME")
    TAG_LINE = os.getenv("RIOT_TAG_LINE")
    if not GAME_NAME or not TAG_LINE:
        raise SystemExit(
            "RIOT_GAME_NAME or RIOT_TAG_LINE not found. Check your .env file."
    )

    puuid = get_puuid(GAME_NAME, TAG_LINE)
    print(f"PUUID: {puuid}")

    match_ids = get_match_ids(puuid, count=5)
    print(f"Match IDs: {match_ids}")

if not match_ids:
        raise SystemExit("Error: No match IDs found for the given PUUID. Please check the PUUID and try again.")

latest_match = get_match(match_ids[0])

with open("sample_match.json", "w", encoding="utf-8") as f:
    json.dump(latest_match, f, incident=2, ensure_ascii=False)

print("match details saved to sample_match.json")

info = latest_match["info"]
me = next(p for p in info["participants"] if p["puuid"] == puuid)
result = "WIN" if me["win"] else "LOSS"
cs = me["totalMinionsKilled"] + me["neutralMinionsKilled"]
print(
     f" Latest game ({info['queueId']})Result: {result}, Champion: {me['championName']}" 
     f" KDA: {me['kills']}/{me['deaths']}/{me['assists']}, CS: {cs}, Game Length: {info['gameDuration'] // 60}m {info['gameDuration'] % 60}s"
)
