from __future__ import annotations

from typing import Any

from app.data import HITSTER_SONGS, POINTS_COMMUNS_QUESTIONS, SONGS_BY_ID

OLYMPIADES_SCALE: list[int] = [10, 8, 7, 6, 5, 4, 3, 2, 1, 1, 0]
POINTS_COMMUNS_SCALE: list[int] = [10, 9, 8, 6, 5, 4, 3, 2, 2, 2, 2]


def _valid_true_timelines() -> list[list[str]]:
    """Return all valid true timelines accounting for the Juliette / Louis (Pot) tie (Avr. 1983)."""
    base = [s.id for s in HITSTER_SONGS]
    swapped = list(base)
    idx_j = swapped.index("juliette")
    idx_l = swapped.index("louis")
    swapped[idx_j], swapped[idx_l] = swapped[idx_l], swapped[idx_j]
    return [base, swapped]


_TRUE_TIMELINES = _valid_true_timelines()
_VALID_TRUE_PAIRS: set[tuple[str, str]] = {
    (tl[i], tl[i + 1]) for tl in _TRUE_TIMELINES for i in range(len(tl) - 1)
}
_VALID_TRUE_TRIOS: set[tuple[str, str, str]] = {
    (tl[i], tl[i + 1], tl[i + 2]) for tl in _TRUE_TIMELINES for i in range(len(tl) - 2)
}


def is_chronological_pair(a: str, b: str) -> bool:
    return SONGS_BY_ID[a].date_key <= SONGS_BY_ID[b].date_key


def score_hitster_trio(member_ids: list[str]) -> tuple[int, str]:
    """Score a trio of 3 player IDs according to Hitster Humain rules."""
    if len(member_ids) != 3:
        raise ValueError(f"Expected 3 members in a trio, got {len(member_ids)}")
    a, b, c = member_ids
    ab_chrono = is_chronological_pair(a, b)
    bc_chrono = is_chronological_pair(b, c)

    if ab_chrono and bc_chrono:
        if (a, b, c) in _VALID_TRUE_TRIOS:
            return 5, "Trio exact dans la vraie frise"
        return 3, "Trio chronologique"

    if (ab_chrono and (a, b) in _VALID_TRUE_PAIRS) or (bc_chrono and (b, c) in _VALID_TRUE_PAIRS):
        return 2, "Duo exact dans la vraie frise"

    if ab_chrono or bc_chrono:
        return 1, "Duo chronologique"

    return 0, "Ordre inversé"


def rank_scores_to_olympiades(
    raw_scores: dict[int, float],
    scale: list[int] = OLYMPIADES_SCALE,
) -> dict[int, int]:
    """Convert raw team scores to balanced olympiades points (10..0). Ties share higher rank's points."""
    if not raw_scores:
        return {}
    if all(v <= 0 for v in raw_scores.values()):
        return {tid: 0 for tid in raw_scores}

    sorted_items = sorted(raw_scores.items(), key=lambda kv: kv[1], reverse=True)
    result: dict[int, int] = {}
    current_rank = 0
    prev_val: float | None = None
    for idx, (tid, val) in enumerate(sorted_items):
        if prev_val is None or val < prev_val:
            current_rank = idx
            prev_val = val
        pts = scale[current_rank] if current_rank < len(scale) else 0
        result[tid] = pts
    return result


def score_points_communs_round(
    target: int,
    guesses: dict[int, int],
) -> dict[int, dict[str, Any]]:
    """Score a single Points Communs round for all teams that submitted a guess."""
    if not guesses:
        return {}
    diffs = {tid: abs(g - target) for tid, g in guesses.items()}
    unique_diffs = sorted(set(diffs.values()))

    round_results: dict[int, dict[str, Any]] = {}
    for tid, g in guesses.items():
        d = diffs[tid]
        pts = 0
        if d == 0:
            pts = 3
        elif unique_diffs[0] > 0 and d == unique_diffs[0]:
            pts = 2
        elif unique_diffs[0] == 0 and len(unique_diffs) > 1 and d == unique_diffs[1] and d <= 2 or unique_diffs[0] > 0 and len(unique_diffs) > 1 and d == unique_diffs[1]:
            pts = 1
        round_results[tid] = {"guess": g, "diff": d, "round_pts": pts}
    return round_results


def score_points_communs(
    team_ids: list[int],
    guesses_by_q: dict[int, dict[int, int]],
    revealed: dict[str, bool],
    camille_states: dict[str, str],
) -> dict[str, Any]:
    """Compute per-round results, raw totals, and balanced olympiades points for Points Communs."""
    raw_totals: dict[int, int] = {tid: 0 for tid in team_ids}
    rounds_out: list[dict[str, Any]] = []
    any_revealed = False

    for q in POINTS_COMMUNS_QUESTIONS:
        qid = int(q["id"])
        q_key = str(qid)
        is_revealed = bool(revealed.get(q_key, False))
        camille_state = camille_states.get(q_key, "excluded")
        target = int(q["base_count"]) + (1 if camille_state == "yes" else 0)
        total_people = int(q["total_respondents"]) + (0 if camille_state == "excluded" else 1)

        q_guesses = guesses_by_q.get(qid, {})
        round_scores = score_points_communs_round(target, q_guesses) if is_revealed else {}
        if is_revealed:
            any_revealed = True
            for tid, info in round_scores.items():
                if tid in raw_totals:
                    raw_totals[tid] += int(info["round_pts"])

        yes_list = list(q["yes_players"])
        if camille_state == "yes":
            yes_list.append("Camille")
            yes_list.sort(key=str.lower)

        rounds_out.append(
            {
                "id": qid,
                "short": q["short"],
                "label": q["label"],
                "revealed": is_revealed,
                "camille_state": camille_state,
                "total_people": total_people,
                "guesses": {str(tid): g for tid, g in q_guesses.items()},
                # Anti-cheat: only send answer & yes_players when revealed
                "target": target if is_revealed else None,
                "yes_players": yes_list if is_revealed else None,
                "round_scores": {str(tid): info for tid, info in round_scores.items()},
            }
        )

    if any_revealed:
        olympiades = rank_scores_to_olympiades(
            {tid: float(v) for tid, v in raw_totals.items()},
            scale=POINTS_COMMUNS_SCALE,
        )
        # Ensure teams with 0 raw points always receive the bottom floor (2 pts)
        for tid, raw_val in raw_totals.items():
            if raw_val == 0:
                olympiades[tid] = POINTS_COMMUNS_SCALE[-1]
    else:
        olympiades = {tid: 0 for tid in team_ids}
    return {
        "rounds": rounds_out,
        "raw_totals": {str(tid): v for tid, v in raw_totals.items()},
        "olympiades": olympiades,
    }


def kahoot_individual_points(rank: int | None) -> int:
    """Individual Kahoot points from Camille_Animation_30.txt."""
    if rank is None or rank >= 20:
        return 1
    if rank == 1:
        return 10
    if rank == 2:
        return 8
    if rank == 3:
        return 7
    if 4 <= rank <= 7:
        return 5
    if 8 <= rank <= 11:
        return 4
    if 12 <= rank <= 15:
        return 3
    if 16 <= rank <= 19:
        return 2
    return 1


def score_kahoot(
    teams: list[dict[str, Any]],
    ranks_by_player: dict[str, int],
    mode: str = "balanced",
) -> dict[str, Any]:
    """Aggregate individual Kahoot ranks into team scores."""
    team_ids = [int(t["id"]) for t in teams]
    if not ranks_by_player:
        return {
            "mode": mode,
            "raw_totals": {str(tid): 0 for tid in team_ids},
            "olympiades": {tid: 0 for tid in team_ids},
        }

    raw_totals: dict[int, int] = {}
    for t in teams:
        tid = int(t["id"])
        total = 0
        for pid in t["member_ids"]:
            total += kahoot_individual_points(ranks_by_player.get(pid))
        raw_totals[tid] = total

    if mode == "raw":
        olympiades = dict(raw_totals)
    else:
        olympiades = rank_scores_to_olympiades({tid: float(v) for tid, v in raw_totals.items()})

    return {
        "mode": mode,
        "raw_totals": {str(tid): v for tid, v in raw_totals.items()},
        "olympiades": olympiades,
    }


def score_chaise(
    team_ids: list[int],
    enabled: bool,
    eliminated_order: list[int],
) -> dict[int, int]:
    """Score Chaise Musicale des Objets based on elimination order (first eliminated = 11th)."""
    if not enabled or not eliminated_order or not team_ids:
        return {tid: 0 for tid in team_ids}

    n = len(team_ids)
    # Build points from bottom (11th -> index n-1) to top (1st -> index 0)
    points: dict[int, int] = {}
    valid_elim = [tid for tid in eliminated_order if tid in team_ids]

    for elim_idx, tid in enumerate(valid_elim):
        rank_index = (n - 1) - elim_idx  # 0-based rank (n-1 = last place, 0 = 1st place)
        pts = OLYMPIADES_SCALE[rank_index] if 0 <= rank_index < len(OLYMPIADES_SCALE) else 0
        points[tid] = pts

    # Remaining survivors share the best remaining rank
    survivors = [tid for tid in team_ids if tid not in points]
    if survivors:
        survivor_rank_index = max(0, (n - 1) - len(valid_elim))
        # When 10 of 11 are eliminated, survivor_rank_index == 0 -> 10 pts
        # While game is still in progress, survivors share the highest rank they can currently claim
        top_rank = 0 if len(survivors) == 1 else survivor_rank_index
        pts = OLYMPIADES_SCALE[top_rank] if 0 <= top_rank < len(OLYMPIADES_SCALE) else 0
        for tid in survivors:
            points[tid] = pts

    return points


def compute_leaderboard(
    teams: list[dict[str, Any]],
    pc_olympiades: dict[int, int],
    kahoot_olympiades: dict[int, int],
    chaise_enabled: bool,
    chaise_olympiades: dict[int, int],
    bonus_by_team: dict[int, int],
) -> list[dict[str, Any]]:
    """Compute sorted team-only leaderboard with per-game breakdown."""
    rows: list[dict[str, Any]] = []
    for t in teams:
        tid = int(t["id"])
        h_pts = int(t["hitster_score"])
        pc_pts = int(pc_olympiades.get(tid, 0))
        k_pts = int(kahoot_olympiades.get(tid, 0))
        c_pts = int(chaise_olympiades.get(tid, 0)) if chaise_enabled else 0
        b_pts = int(bonus_by_team.get(tid, 0))
        total = h_pts + pc_pts + k_pts + c_pts + b_pts
        rows.append(
            {
                "team_id": tid,
                "position": int(t["position"]),
                "name": t["name"],
                "members": [SONGS_BY_ID[pid].player for pid in t["member_ids"]],
                "hitster": h_pts,
                "points_communs": pc_pts,
                "kahoot": k_pts,
                "chaise": c_pts if chaise_enabled else None,
                "bonus": b_pts,
                "total": total,
            }
        )

    rows.sort(key=lambda r: (-r["total"], -r["hitster"], r["position"]))
    # Assign competition rank (1, 1, 3...)
    prev_total: int | None = None
    rank = 0
    for idx, row in enumerate(rows):
        if prev_total is None or row["total"] < prev_total:
            rank = idx + 1
            prev_total = row["total"]
        row["rank"] = rank
    return rows
