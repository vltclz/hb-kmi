# HB Kmi — 30th Birthday Olympics PWA

<p align="center">
  <img src="static/icon.svg" alt="HB Kmi 30" width="120" />
</p>

A vibe-coded, mobile-first web app built for a friend's 30th birthday weekend to organize live party games, form teams, and track a balanced multi-game olympiads leaderboard from two hosts' phones.

## Stack

- **Backend:** Python 3.12+, FastAPI, Uvicorn, SQLite (WAL mode), `itsdangerous` signed PIN session cookies
- **Frontend:** Vanilla HTML/CSS/JS SPA (zero build step), SortableJS for touch drag-and-drop, iOS PWA (`manifest.json` + custom vector SVG & PNG icons)
- **Tests & Tooling:** `uv`, `pytest`, `ruff`

## Games & Features

- **Hitster Humain:** Anti-cheat vertical drag-and-drop timeline (release dates hidden in both UI and API until frozen), automatic trio creation (33 players -> 11 teams), chronological & adjacency scoring (`5 / 3 / 2 / 1 / 0` pts) with tie handling, Loup-Garou team name picker, and full cascade reset.
- **Jeu des Points Communs:** 10 trivia rounds parsed from the guests' questionnaire CSV (with deduplication), compact 11-team guess grid, anti-cheat reveal toggle with expandable respondent list, and balanced rank-based points.
- **Kahoot:** Fast Top-19 individual rank picker automatically aggregated into team scores (balanced `0–10` or raw mode).
- **Chaise Musicale des Objets (optional):** Enable/disable toggle, built-in 10-object host prompt list, one-tap elimination tracker with undo.
- **Bonus / Malus:** Arbitrary `+/-` point adjustments with quick reason presets and deletable history.
- **Leaderboard:** Team-only live rankings with per-game breakdown badges and a distraction-free presentation mode.

## Run Locally

```bash
uv sync
HBKMI_PIN=3030 uv run uvicorn app.main:app --reload --port 8095
```

Open `http://127.0.0.1:8095` and unlock with PIN `3030`.

## Run Tests

```bash
uv run ruff check app tests
uv run pytest -v
```
