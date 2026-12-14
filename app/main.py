from __future__ import annotations

import json
import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from itsdangerous import BadSignature, URLSafeSerializer
from pydantic import BaseModel, Field

from app.data import (
    CHAISE_OBJECTS,
    HITSTER_SONGS,
    LOUP_GAROU_NAMES,
    SONGS_BY_ID,
)
from app.db import (
    get_conn,
    get_meta,
    get_meta_json,
    init_db,
    now_iso,
    reset_all_from_hitster,
    set_meta,
    set_meta_json,
)
from app.scoring import (
    compute_leaderboard,
    score_chaise,
    score_hitster_trio,
    score_kahoot,
    score_points_communs,
)

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
AUTH_COOKIE_NAME = "hbkmi_auth"
_FALLBACK_SECRET = secrets.token_hex(32)


def _get_pin() -> str:
    return os.environ.get("HBKMI_PIN", "3030").strip()


def _get_serializer() -> URLSafeSerializer:
    secret = os.environ.get("HBKMI_SECRET", _FALLBACK_SECRET)
    return URLSafeSerializer(secret, salt="hbkmi-auth-v1")


def _is_authenticated(request: Request) -> bool:
    token = request.cookies.get(AUTH_COOKIE_NAME)
    if not token:
        return False
    try:
        data = _get_serializer().loads(token)
        return isinstance(data, dict) and data.get("ok") is True and data.get("pin_hash") == _get_pin()
    except BadSignature:
        return False


def require_auth(request: Request) -> None:
    if not _is_authenticated(request):
        raise HTTPException(status_code=401, detail="Code PIN requis")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="HB Kmi", lifespan=lifespan)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def build_state() -> dict[str, Any]:
    with get_conn() as conn:
        frozen = get_meta(conn, "hitster_frozen", "0") == "1"
        order: list[str] = get_meta_json(conn, "hitster_order", [])
        kahoot_mode = get_meta(conn, "kahoot_mode", "balanced")
        chaise_enabled = get_meta(conn, "chaise_enabled", "0") == "1"
        chaise_eliminated: list[int] = get_meta_json(conn, "chaise_eliminated", [])
        pc_revealed: dict[str, bool] = get_meta_json(conn, "pc_revealed", {})
        pc_camille: dict[str, str] = get_meta_json(conn, "pc_camille", {})

        team_rows = conn.execute("SELECT * FROM teams ORDER BY position ASC").fetchall()
        teams: list[dict[str, Any]] = []
        for row in team_rows:
            member_ids = json.loads(row["member_ids"])
            teams.append(
                {
                    "id": int(row["id"]),
                    "position": int(row["position"]),
                    "name": row["name"],
                    "member_ids": member_ids,
                    "members": [SONGS_BY_ID[pid].player for pid in member_ids],
                    "hitster_score": int(row["hitster_score"]),
                    "hitster_reason": row["hitster_reason"],
                }
            )

        team_ids = [t["id"] for t in teams]

        guesses_by_q: dict[int, dict[int, int]] = {}
        for row in conn.execute("SELECT question_id, team_id, guess FROM pc_guesses").fetchall():
            if row["guess"] is not None:
                guesses_by_q.setdefault(int(row["question_id"]), {})[int(row["team_id"])] = int(row["guess"])

        kahoot_ranks: dict[str, str] = {}
        ranks_by_player: dict[str, int] = {}
        for row in conn.execute("SELECT rank, player_id FROM kahoot_ranks ORDER BY rank ASC").fetchall():
            r = int(row["rank"])
            pid = str(row["player_id"])
            kahoot_ranks[str(r)] = pid
            ranks_by_player[pid] = r

        bonus_entries: list[dict[str, Any]] = []
        bonus_by_team: dict[int, int] = {tid: 0 for tid in team_ids}
        for row in conn.execute("SELECT * FROM bonus_entries ORDER BY id DESC").fetchall():
            tid = int(row["team_id"])
            delta = int(row["delta"])
            if tid in bonus_by_team:
                bonus_by_team[tid] += delta
            bonus_entries.append(
                {
                    "id": int(row["id"]),
                    "team_id": tid,
                    "delta": delta,
                    "reason": row["reason"],
                    "created_at": row["created_at"],
                }
            )

    placed_set = set(order)
    pool = sorted(
        [s.id for s in HITSTER_SONGS if s.id not in placed_set],
        key=lambda pid: SONGS_BY_ID[pid].player.lower(),
    )

    songs_payload: dict[str, dict[str, Any]] = {}
    for s in HITSTER_SONGS:
        item: dict[str, Any] = {
            "id": s.id,
            "player": s.player,
            "artist": s.artist,
            "title": s.title,
        }
        # Anti-cheat: never expose release date or true index until Hitster is frozen
        if frozen:
            item["date_label"] = s.date_label
            item["true_index"] = s.true_index
        songs_payload[s.id] = item

    pc_result = score_points_communs(team_ids, guesses_by_q, pc_revealed, pc_camille)
    kahoot_result = score_kahoot(teams, ranks_by_player, mode=kahoot_mode)
    chaise_olympiades = score_chaise(team_ids, chaise_enabled, chaise_eliminated)
    leaderboard = compute_leaderboard(
        teams=teams,
        pc_olympiades=pc_result["olympiades"],
        kahoot_olympiades=kahoot_result["olympiades"],
        chaise_enabled=chaise_enabled,
        chaise_olympiades=chaise_olympiades,
        bonus_by_team=bonus_by_team,
    )

    return {
        "hitster": {
            "frozen": frozen,
            "order": order,
            "pool": pool,
            "total_players": len(HITSTER_SONGS),
            "songs": songs_payload,
        },
        "teams": teams,
        "loup_garou_names": LOUP_GAROU_NAMES,
        "points_communs": {
            "rounds": pc_result["rounds"],
            "raw_totals": pc_result["raw_totals"],
            "olympiades": {str(k): v for k, v in pc_result["olympiades"].items()},
        },
        "kahoot": {
            "mode": kahoot_mode,
            "ranks": kahoot_ranks,
            "raw_totals": kahoot_result["raw_totals"],
            "olympiades": {str(k): v for k, v in kahoot_result["olympiades"].items()},
        },
        "chaise": {
            "enabled": chaise_enabled,
            "eliminated": chaise_eliminated,
            "objects": CHAISE_OBJECTS,
            "olympiades": {str(k): v for k, v in chaise_olympiades.items()},
        },
        "bonus": {
            "entries": bonus_entries,
            "totals": {str(k): v for k, v in bonus_by_team.items()},
        },
        "leaderboard": leaderboard,
    }


# --- Static / PWA routes ---


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/manifest.json", include_in_schema=False)
def manifest() -> FileResponse:
    return FileResponse(STATIC_DIR / "manifest.json", media_type="application/manifest+json")


@app.get("/apple-touch-icon.png", include_in_schema=False)
def apple_touch_icon() -> FileResponse:
    return FileResponse(STATIC_DIR / "apple-touch-icon.png", media_type="image/png")


@app.get("/icon.svg", include_in_schema=False)
def icon_svg() -> FileResponse:
    return FileResponse(STATIC_DIR / "icon.svg", media_type="image/svg+xml")


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> FileResponse:
    return FileResponse(STATIC_DIR / "apple-touch-icon.png", media_type="image/png")


# --- Auth & Health ---


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/auth/status")
def auth_status(request: Request) -> dict[str, bool]:
    return {"authenticated": _is_authenticated(request)}


class LoginPayload(BaseModel):
    pin: str


@app.post("/api/auth/login")
def auth_login(payload: LoginPayload, request: Request, response: Response) -> dict[str, bool]:
    if payload.pin.strip() != _get_pin():
        raise HTTPException(status_code=401, detail="Mauvais code PIN")
    token = _get_serializer().dumps({"ok": True, "pin_hash": _get_pin()})
    is_https = request.headers.get("x-forwarded-proto") == "https" or request.url.scheme == "https"
    response.set_cookie(
        key=AUTH_COOKIE_NAME,
        value=token,
        max_age=30 * 86400,
        httponly=True,
        samesite="lax",
        secure=is_https,
    )
    return {"ok": True}


@app.post("/api/auth/logout")
def auth_logout(response: Response) -> dict[str, bool]:
    response.delete_cookie(AUTH_COOKIE_NAME)
    return {"ok": True}


# --- State & Hitster ---


@app.get("/api/state", dependencies=[Depends(require_auth)])
def get_state() -> dict[str, Any]:
    return build_state()


class HitsterOrderPayload(BaseModel):
    order: list[str]


@app.put("/api/hitster/order", dependencies=[Depends(require_auth)])
def update_hitster_order(payload: HitsterOrderPayload) -> dict[str, Any]:
    if len(payload.order) != len(set(payload.order)):
        raise HTTPException(status_code=400, detail="Doublon dans la frise")
    invalid = [pid for pid in payload.order if pid not in SONGS_BY_ID]
    if invalid:
        raise HTTPException(status_code=400, detail=f"Joueurs inconnus: {invalid}")

    with get_conn() as conn:
        if get_meta(conn, "hitster_frozen", "0") == "1":
            raise HTTPException(status_code=409, detail="Le Hitster est figé. Réinitialisez-le pour modifier.")
        set_meta_json(conn, "hitster_order", payload.order)

    return build_state()


@app.post("/api/hitster/validate", dependencies=[Depends(require_auth)])
def validate_hitster() -> dict[str, Any]:
    with get_conn() as conn:
        if get_meta(conn, "hitster_frozen", "0") == "1":
            return build_state()
        order: list[str] = get_meta_json(conn, "hitster_order", [])
        if len(order) != len(HITSTER_SONGS):
            raise HTTPException(
                status_code=400,
                detail=f"Placez les {len(HITSTER_SONGS)} joueurs avant de valider ({len(order)}/{len(HITSTER_SONGS)}).",
            )
        conn.execute("DELETE FROM teams")
        for idx in range(0, len(order), 3):
            pos = idx // 3 + 1
            trio = order[idx : idx + 3]
            pts, reason = score_hitster_trio(trio)
            conn.execute(
                """
                INSERT INTO teams (id, position, name, member_ids, hitster_score, hitster_reason)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (pos, pos, f"Équipe {pos}", json.dumps(trio), pts, reason),
            )
        set_meta(conn, "hitster_frozen", "1")

    return build_state()


@app.post("/api/hitster/reset", dependencies=[Depends(require_auth)])
def reset_hitster() -> dict[str, Any]:
    with get_conn() as conn:
        reset_all_from_hitster(conn)
    return build_state()


class TeamNamePayload(BaseModel):
    name: str = Field(min_length=1, max_length=60)


@app.patch("/api/teams/{team_id}", dependencies=[Depends(require_auth)])
def rename_team(team_id: int, payload: TeamNamePayload) -> dict[str, Any]:
    with get_conn() as conn:
        cur = conn.execute("UPDATE teams SET name = ? WHERE id = ?", (payload.name.strip(), team_id))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Équipe introuvable")
    return build_state()


# --- Points Communs ---


class GuessesPayload(BaseModel):
    guesses: dict[str, int | None]


@app.put("/api/points-communs/{question_id}/guesses", dependencies=[Depends(require_auth)])
def save_pc_guesses(question_id: int, payload: GuessesPayload) -> dict[str, Any]:
    if not (1 <= question_id <= 10):
        raise HTTPException(status_code=400, detail="Question invalide")
    with get_conn() as conn:
        for tid_str, val in payload.guesses.items():
            tid = int(tid_str)
            if val is None:
                conn.execute("DELETE FROM pc_guesses WHERE question_id = ? AND team_id = ?", (question_id, tid))
            else:
                if val < 0 or val > 40:
                    raise HTTPException(status_code=400, detail="Estimation hors bornes (0–40)")
                conn.execute(
                    """
                    INSERT INTO pc_guesses (question_id, team_id, guess) VALUES (?, ?, ?)
                    ON CONFLICT(question_id, team_id) DO UPDATE SET guess = excluded.guess
                    """,
                    (question_id, tid, val),
                )
    return build_state()


class RevealPayload(BaseModel):
    revealed: bool


@app.post("/api/points-communs/{question_id}/reveal", dependencies=[Depends(require_auth)])
def reveal_pc_round(question_id: int, payload: RevealPayload) -> dict[str, Any]:
    if not (1 <= question_id <= 10):
        raise HTTPException(status_code=400, detail="Question invalide")
    with get_conn() as conn:
        revealed = get_meta_json(conn, "pc_revealed", {})
        revealed[str(question_id)] = payload.revealed
        set_meta_json(conn, "pc_revealed", revealed)
    return build_state()


class CamilleTogglePayload(BaseModel):
    state: Literal["excluded", "yes", "no"]


@app.post("/api/points-communs/{question_id}/camille", dependencies=[Depends(require_auth)])
def toggle_pc_camille(question_id: int, payload: CamilleTogglePayload) -> dict[str, Any]:
    if not (1 <= question_id <= 10):
        raise HTTPException(status_code=400, detail="Question invalide")
    with get_conn() as conn:
        camille = get_meta_json(conn, "pc_camille", {})
        camille[str(question_id)] = payload.state
        set_meta_json(conn, "pc_camille", camille)
    return build_state()


# --- Kahoot ---


class KahootRanksPayload(BaseModel):
    ranks: dict[str, str]


@app.put("/api/kahoot/ranks", dependencies=[Depends(require_auth)])
def save_kahoot_ranks(payload: KahootRanksPayload) -> dict[str, Any]:
    cleaned: dict[int, str] = {}
    seen_players: set[str] = set()
    for rank_str, pid in payload.ranks.items():
        if not pid:
            continue
        r = int(rank_str)
        if r < 1 or r > 33:
            raise HTTPException(status_code=400, detail="Rang invalide (1–33)")
        if pid not in SONGS_BY_ID:
            raise HTTPException(status_code=400, detail=f"Joueur inconnu: {pid}")
        if pid in seen_players:
            raise HTTPException(status_code=400, detail=f"Joueur en double: {pid}")
        seen_players.add(pid)
        cleaned[r] = pid

    with get_conn() as conn:
        conn.execute("DELETE FROM kahoot_ranks")
        for r, pid in cleaned.items():
            conn.execute("INSERT INTO kahoot_ranks (rank, player_id) VALUES (?, ?)", (r, pid))
    return build_state()


class KahootModePayload(BaseModel):
    mode: Literal["balanced", "raw"]


@app.post("/api/kahoot/mode", dependencies=[Depends(require_auth)])
def set_kahoot_mode(payload: KahootModePayload) -> dict[str, Any]:
    with get_conn() as conn:
        set_meta(conn, "kahoot_mode", payload.mode)
    return build_state()


# --- Chaise Musicale ---


class ChaiseTogglePayload(BaseModel):
    enabled: bool


@app.post("/api/chaise/toggle", dependencies=[Depends(require_auth)])
def toggle_chaise(payload: ChaiseTogglePayload) -> dict[str, Any]:
    with get_conn() as conn:
        set_meta(conn, "chaise_enabled", "1" if payload.enabled else "0")
    return build_state()


class ChaiseEliminatePayload(BaseModel):
    team_id: int


@app.post("/api/chaise/eliminate", dependencies=[Depends(require_auth)])
def eliminate_chaise(payload: ChaiseEliminatePayload) -> dict[str, Any]:
    with get_conn() as conn:
        elim: list[int] = get_meta_json(conn, "chaise_eliminated", [])
        if payload.team_id not in elim:
            elim.append(payload.team_id)
            set_meta_json(conn, "chaise_eliminated", elim)
            set_meta(conn, "chaise_enabled", "1")
    return build_state()


@app.post("/api/chaise/undo", dependencies=[Depends(require_auth)])
def undo_chaise() -> dict[str, Any]:
    with get_conn() as conn:
        elim: list[int] = get_meta_json(conn, "chaise_eliminated", [])
        if elim:
            elim.pop()
            set_meta_json(conn, "chaise_eliminated", elim)
    return build_state()


@app.post("/api/chaise/reset", dependencies=[Depends(require_auth)])
def reset_chaise() -> dict[str, Any]:
    with get_conn() as conn:
        set_meta_json(conn, "chaise_eliminated", [])
    return build_state()


# --- Bonus / Malus ---


class BonusPayload(BaseModel):
    team_id: int
    delta: int = Field(ge=-50, le=50)
    reason: str = Field(min_length=1, max_length=80)


@app.post("/api/bonus", dependencies=[Depends(require_auth)])
def add_bonus(payload: BonusPayload) -> dict[str, Any]:
    if payload.delta == 0:
        raise HTTPException(status_code=400, detail="Le nombre de points doit être différent de 0")
    with get_conn() as conn:
        exists = conn.execute("SELECT 1 FROM teams WHERE id = ?", (payload.team_id,)).fetchone()
        if not exists:
            raise HTTPException(status_code=404, detail="Équipe introuvable")
        conn.execute(
            "INSERT INTO bonus_entries (team_id, delta, reason, created_at) VALUES (?, ?, ?, ?)",
            (payload.team_id, payload.delta, payload.reason.strip(), now_iso()),
        )
    return build_state()


@app.delete("/api/bonus/{entry_id}", dependencies=[Depends(require_auth)])
def delete_bonus(entry_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        conn.execute("DELETE FROM bonus_entries WHERE id = ?", (entry_id,))
    return build_state()
