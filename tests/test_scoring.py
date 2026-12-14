from __future__ import annotations

from pathlib import Path

from app.data import HITSTER_SONGS, LOUP_GAROU_NAMES, POINTS_COMMUNS_QUESTIONS
from app.db import get_conn, init_db, reset_all_from_hitster, set_meta, set_meta_json
from app.scoring import (
    compute_leaderboard,
    kahoot_individual_points,
    rank_scores_to_olympiades,
    score_chaise,
    score_hitster_trio,
    score_kahoot,
    score_points_communs,
)


def test_data_integrity() -> None:
    assert len(HITSTER_SONGS) == 33
    assert len(LOUP_GAROU_NAMES) == 11
    ids = {s.id for s in HITSTER_SONGS}
    assert "valentin" not in ids
    assert "gautier" not in ids
    assert len(POINTS_COMMUNS_QUESTIONS) == 10
    # 34 anonymized respondents in questionnaire.csv
    for q in POINTS_COMMUNS_QUESTIONS:
        assert q["total_respondents"] == 34
        yes_names = {n.lower() for n in q["yes_players"]}
        no_names = {n.lower() for n in q["no_players"]}
        assert len(yes_names) + len(no_names) == 34


def test_hitster_scoring_and_juliette_louis_tie() -> None:
    # Exact contiguous trio
    assert score_hitster_trio(["dacosta", "paul", "virginie"])[0] == 5
    # Juliette & Louis interchangeable for exact contiguous trio
    assert score_hitster_trio(["pierre_louis", "juliette", "louis"])[0] == 5
    assert score_hitster_trio(["pierre_louis", "louis", "juliette"])[0] == 5
    assert score_hitster_trio(["juliette", "louis", "vic"])[0] == 5
    assert score_hitster_trio(["louis", "juliette", "vic"])[0] == 5
    # Chronological but not contiguous
    assert score_hitster_trio(["dacosta", "alienor", "camille"])[0] == 3
    # Adjacent true pair + out-of-order third
    assert score_hitster_trio(["camille", "dacosta", "paul"])[0] == 2
    assert score_hitster_trio(["louis", "juliette", "dacosta"])[0] == 2
    # Chronological pair (not contiguous) + out-of-order third
    assert score_hitster_trio(["camille", "dacosta", "alienor"])[0] == 1
    # Strictly reversed
    assert score_hitster_trio(["camille", "lucas", "jo"])[0] == 0


def test_rank_scores_ties() -> None:
    raw = {1: 10.0, 2: 10.0, 3: 5.0, 4: 0.0}
    res = rank_scores_to_olympiades(raw)
    assert res[1] == 10
    assert res[2] == 10
    assert res[3] == 7  # 3rd place (index 2)
    assert res[4] == 6  # 4th place (index 3)


def test_points_communs_anti_cheat_and_scoring() -> None:
    team_ids = [1, 2, 3]
    q1_base = int(POINTS_COMMUNS_QUESTIONS[0]["base_count"])
    guesses = {1: {1: q1_base, 2: q1_base + 1, 3: q1_base + 5}}

    # Before reveal, target is hidden and olympiades pts are 0
    hidden = score_points_communs(team_ids, guesses, {}, {})
    assert hidden["rounds"][0]["target"] is None
    assert hidden["olympiades"] == {1: 0, 2: 0, 3: 0}

    # After reveal, exact gets 3, +/-1 gets 1, +5 gets 0 (bottom floor 2 pts)
    shown = score_points_communs(team_ids, guesses, {"1": True}, {"1": "excluded"})
    assert shown["rounds"][0]["target"] == q1_base
    assert shown["raw_totals"] == {"1": 3, "2": 1, "3": 0}
    assert shown["olympiades"][1] == 10
    assert shown["olympiades"][2] == 9
    assert shown["olympiades"][3] == 2

    # Camille toggle +1
    with_camille = score_points_communs(team_ids, guesses, {"1": True}, {"1": "yes"})
    assert with_camille["rounds"][0]["target"] == q1_base + 1


def test_kahoot_scoring() -> None:
    assert kahoot_individual_points(1) == 10
    assert kahoot_individual_points(2) == 8
    assert kahoot_individual_points(3) == 7
    assert kahoot_individual_points(4) == 5
    assert kahoot_individual_points(7) == 5
    assert kahoot_individual_points(8) == 4
    assert kahoot_individual_points(12) == 3
    assert kahoot_individual_points(16) == 2
    assert kahoot_individual_points(20) == 1
    assert kahoot_individual_points(None) == 1

    teams = [
        {"id": 1, "member_ids": ["dacosta", "paul", "virginie"]},
        {"id": 2, "member_ids": ["natasha", "alienor", "antonin"]},
    ]
    res = score_kahoot(teams, {"dacosta": 1, "natasha": 2}, mode="balanced")
    # Team 1: 10 + 1 + 1 = 12; Team 2: 8 + 1 + 1 = 10
    assert res["raw_totals"] == {"1": 12, "2": 10}
    assert res["olympiades"] == {1: 10, 2: 8}


def test_chaise_and_leaderboard() -> None:
    team_ids = list(range(1, 12))
    assert score_chaise(team_ids, False, [1, 2]) == {tid: 0 for tid in team_ids}
    pts = score_chaise(team_ids, True, [11, 10, 9, 8, 7, 6, 5, 4, 3, 2])
    assert pts[1] == 10  # winner
    assert pts[2] == 8   # 2nd
    assert pts[11] == 0  # 11th

    teams = [
        {"id": 1, "position": 1, "name": "Les Loup-Garous", "member_ids": ["dacosta", "paul", "virginie"], "hitster_score": 5},
        {"id": 2, "position": 2, "name": "Les Sorcières", "member_ids": ["natasha", "alienor", "antonin"], "hitster_score": 3},
    ]
    lb = compute_leaderboard(teams, {1: 8, 2: 10}, {1: 10, 2: 8}, True, {1: 10, 2: 8}, {1: -2, 2: 4})
    # Team 1: 5 + 8 + 10 + 10 - 2 = 31; Team 2: 3 + 10 + 8 + 8 + 4 = 33
    assert lb[0]["team_id"] == 2
    assert lb[0]["total"] == 33
    assert lb[1]["team_id"] == 1
    assert lb[1]["total"] == 31


def test_db_reset_cascade(tmp_path: Path) -> None:
    db_file = tmp_path / "test.db"
    init_db(db_file)
    with get_conn(db_file) as conn:
        set_meta(conn, "hitster_frozen", "1")
        set_meta_json(conn, "hitster_order", ["dacosta", "paul", "virginie"])
        conn.execute(
            "INSERT INTO teams (id, position, name, member_ids, hitster_score, hitster_reason) VALUES (1, 1, 'T1', '[]', 5, 'ok')"
        )
        conn.execute("INSERT INTO pc_guesses (question_id, team_id, guess) VALUES (1, 1, 12)")
        conn.execute("INSERT INTO kahoot_ranks (rank, player_id) VALUES (1, 'dacosta')")
        conn.execute("INSERT INTO bonus_entries (team_id, delta, reason, created_at) VALUES (1, 3, 'Killer', '2026-12-11')")

        reset_all_from_hitster(conn)

        assert conn.execute("SELECT COUNT(*) FROM teams").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM pc_guesses").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM kahoot_ranks").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM bonus_entries").fetchone()[0] == 0
