# LoL Tracker

A local League of Legends match tracker and winrate analyzer built with Python, the Riot Games API, and (upcoming) SQLite + FastAPI.

> **Status:** Early development (Step 1 complete). The API client currently fetches a player's PUUID, recent match IDs, and latest full match JSON. Database storage, sync logic, and the web dashboard are in progress.

## Current Features

- Resolves a Riot ID (`gameName` / `tagLine`) to a `PUUID` using `ACCOUNT-V1`
- Fetches recent match IDs using `MATCH-V5`
- Downloads the full match payload, saves it locally to `sample_match.json`, and prints a quick summary (champion, queue ID, win/loss, KDA, CS)
- Loads your API key safely from a local `.env` file via `python-dotenv`

## Project Structure

```text
lol-tracker/
├── riot_client.py     # Riot API client (ACCOUNT-V1 & MATCH-V5)
├── requirements.txt   # Python dependencies
├── .env.example       # Template for required environment variables
├── .gitignore         # Keeps secrets, venv, DB, and raw match dumps out of Git
└── README.md
```

*(Files created locally such as `.env`, `.venv/`, `sample_match.json`, and the upcoming `tracker.db` are gitignored.)*

## Tech Stack

- **Current:** Python 3.10+, `requests`, `python-dotenv`, Riot Games API (`ACCOUNT-V1`, `MATCH-V5`)
- **Planned:** SQLite (`sqlite3`), FastAPI, Uvicorn, HTML/CSS/vanilla JavaScript, Chart.js *(FastAPI and Uvicorn are already listed in `requirements.txt` for upcoming steps)*

## Getting Started

### Prerequisites

- **Python 3.10+**
- A Riot Games **Development API Key** from the [Riot Developer Portal](https://developer.riotgames.com/) *(note: development keys expire every 24 hours and must be regenerated)*

### Setup

1. **Clone the repository and enter the folder:**

   ```bash
   git clone [https://github.com/Halldemos/lol-tracker.git](https://github.com/Halldemos/lol-tracker.git)
   cd lol-tracker
   ```

2. **Create and activate a virtual environment:**

   ```bash
   python -m venv .venv
   ```

   - **Windows (PowerShell):** `.\.venv\Scripts\Activate.ps1`
   - **Windows (Command Prompt):** `.venv\Scripts\activate.bat`
   - **macOS / Linux:** `source .venv/bin/activate`

3. **Install dependencies:**

   ```bash
   pip install -r requirements.txt
   ```

4. **Configure your API key:**

   Copy `.env.example` to `.env` and replace the placeholder with your real Riot key (do not wrap it in quotes):

   ```text
   RIOT_API_KEY=RGAPI-your-actual-key-here
   ```

5. **Set the target player and region in `riot_client.py`:**

   Update `GAME_NAME`, `TAG_LINE` (without `#`), and `REGION` if needed:
   - `"europe"` — EUNE, EUW, TR, RU
   - `"americas"` — NA, BR, LAN, LAS
   - `"asia"` — KR, JP
   - `"sea"` — OCE, SG, TW, VN, PH, TH

6. **Run the script:**

   ```bash
   python riot_client.py
   ```

   You should see the account's PUUID, recent match IDs, and a one-line summary of the latest game, with the full match JSON saved to `sample_match.json`.

## Roadmap

- [x] Riot API client (`ACCOUNT-V1` + `MATCH-V5`) and local `.env` config
- [ ] SQLite schema (`players`, `matches`, `participants`) in `db.py`
- [ ] Incremental match fetcher (`sync.py`) with deduplication and `429` `Retry-After` handling
- [ ] FastAPI backend (`main.py`) serving summary and per-champion stats
- [ ] Local web dashboard with Chart.js visualizations
- [ ] Deeper analytics (e.g., session/tilt winrate, duo synergy, time-of-day heatmap)

## Disclaimer

`lol-tracker` isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games and all associated properties are trademarks or registered trademarks of Riot Games, Inc.
