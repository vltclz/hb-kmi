from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.data import HITSTER_SONGS
from app.db import init_db
from app.main import app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    db_file = tmp_path / "api_test.db"
    monkeypatch.setenv("HBKMI_DB_PATH", str(db_file))
    monkeypatch.setenv("HBKMI_PIN", "1234")
    monkeypatch.setenv("HBKMI_SECRET", "test-secret")
    init_db(db_file)
    return TestClient(app)


def test_auth_and_full_game_flow(client: TestClient) -> None:
    # Unauthenticated rejected
    assert client.get("/api/state").status_code == 401
    assert client.post("/api/auth/login", json={"pin": "9999"}).status_code == 401

    # Login with PIN
    assert client.post("/api/auth/login", json={"pin": "1234"}).status_code == 200
    state = client.get("/api/state").json()
    assert state["hitster"]["frozen"] is False
    # Anti-cheat: date_label must NOT be present before validation
    assert "date_label" not in state["hitster"]["songs"]["dacosta"]

    # Place all 33 songs and validate
    order = [s.id for s in HITSTER_SONGS]
    resp = client.put("/api/hitster/order", json={"order": order})
    assert resp.status_code == 200
    assert len(resp.json()["hitster"]["pool"]) == 0

    validated = client.post("/api/hitster/validate").json()
    assert validated["hitster"]["frozen"] is True
    assert validated["hitster"]["songs"]["dacosta"]["date_label"] == "Mai 1963"
    assert len(validated["teams"]) == 11
    assert all(t["hitster_score"] == 5 for t in validated["teams"])

    # Cannot reorder once frozen
    assert client.put("/api/hitster/order", json={"order": list(reversed(order))}).status_code == 409

    # Rename team 1
    renamed = client.patch("/api/teams/1", json={"name": "Les Loup-Garous"}).json()
    assert renamed["teams"][0]["name"] == "Les Loup-Garous"

    # Points Communs guess + reveal
    client.put("/api/points-communs/1/guesses", json={"guesses": {"1": 15, "2": 10}})
    revealed = client.post("/api/points-communs/1/reveal", json={"revealed": True}).json()
    assert revealed["points_communs"]["rounds"][0]["target"] is not None

    # Kahoot + Chaise + Bonus
    client.put("/api/kahoot/ranks", json={"ranks": {"1": "dacosta", "2": "natasha"}})
    client.post("/api/chaise/eliminate", json={"team_id": 11})
    bonus_state = client.post("/api/bonus", json={"team_id": 1, "delta": 3, "reason": "Killer"}).json()
    assert len(bonus_state["bonus"]["entries"]) == 1
    assert bonus_state["leaderboard"][0]["total"] > 0

    # Reset Hitster wipes everything
    reset_state = client.post("/api/hitster/reset").json()
    assert reset_state["hitster"]["frozen"] is False
    assert reset_state["teams"] == []
    assert reset_state["bonus"]["entries"] == []
    assert reset_state["kahoot"]["ranks"] == {}
    assert reset_state["chaise"]["eliminated"] == []
