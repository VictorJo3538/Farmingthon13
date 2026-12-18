"""
복사해 온 돈다바짜 알고리즘(easytoon_app/mwis)을 DB 없이 돌린다.

dondabazza_ref/etl/optimize.py와 같은 동작이고, 시각화를 위해 아래 두 가지를 더 돌려준다.
  - policies: 모든 정책의 상태 (선택됨 / 후보였으나 제외됨 / 조건 탈락 + 탈락 이유)
  - edges:    모든 정책 사이의 중복 수급 불가 관계 (active=True면 실제 알고리즘 그래프에 들어간 간선)
"""
import uuid
from datetime import date
from types import SimpleNamespace

from easytoon_app.mwis import DPDFSSolver, build_graph


def _key(title: str) -> str:
    """정책명 비교용 키. 띄어쓰기 차이를 무시한다."""
    return "".join(title.split())


def _uid(policy_id: str) -> uuid.UUID:
    return uuid.uuid5(uuid.NAMESPACE_URL, policy_id)


def reject_reason(p: dict, age: int, income: float | None, employed: bool, region: str, district: str) -> str | None:
    """후보에서 빠지는 이유. 후보가 될 수 있으면 None.

    조건은 dondabazza_ref/backend/services/policy_filter.py와 같다(+ 시군구·신뢰도).
    """
    if not p["is_active"]:
        return "신청이 끝났거나 비활성 정책"
    if p["confidence"] < 0.5:
        return f"전처리 신뢰도가 낮음({p['confidence']})"
    if p["is_supplementary"]:
        return "보조 정책(금액 환산 불가)"
    if p["age_min"] is not None and p["age_min"] > age:
        return f"나이 부족(만 {p['age_min']}세 이상)"
    if p["age_max"] is not None and p["age_max"] < age:
        return f"나이 초과(만 {p['age_max']}세 이하)"
    if employed and p["target_unemployed_only"]:
        return "미취업자 전용"
    high, low = p.get("income_threshold"), p.get("income_threshold_min")
    if income is not None and ((high is not None and high < income) or (low is not None and low > income)):
        return "소득 기준 불일치"
    if p["super_region"] not in ("전국", region):
        return f"다른 지역 정책({p['super_region']})"
    if p.get("district", "") not in ("", district):
        return f"다른 시군구 정책({p['district']})"
    return None


def _to_node(p: dict, ids_by_title: dict[str, list[uuid.UUID]]) -> SimpleNamespace:
    return SimpleNamespace(
        id=_uid(p["id"]),
        exclusive_with=[i for name in p["exclusive_with"] for i in ids_by_title.get(_key(name), [])],
        tiers=[SimpleNamespace(**t) for t in p["tiers"]],
        apply_start=date.fromisoformat(p["apply_start"]) if p["apply_start"] else None,
        benefit_start_lag_days=p["benefit_start_lag_days"],
        is_open_ended=p["is_open_ended"],
    )


def all_exclusive_pairs(policies: list[dict]) -> list[tuple[str, str]]:
    """exclusive_with의 정책명을 정책 id로 풀어 (id, id) 쌍으로 돌려준다. 후보 여부와 무관."""
    by_title: dict[str, list[str]] = {}
    for p in policies:
        by_title.setdefault(_key(p["title"]), []).append(p["id"])
    pairs = set()
    for p in policies:
        for name in p["exclusive_with"]:
            for other in by_title.get(_key(name), []):
                if other != p["id"]:
                    pairs.add(tuple(sorted((p["id"], other))))
    return sorted(pairs)


def optimize(policies: list[dict], age: int, income: float | None = None, employed: bool = False,
             region: str = "서울", district: str = "") -> dict:
    reasons = {p["id"]: reject_reason(p, age, income, employed, region, district) for p in policies}
    candidates = [p for p in policies if reasons[p["id"]] is None]

    ids_by_title: dict[str, list[uuid.UUID]] = {}
    for p in candidates:
        ids_by_title.setdefault(_key(p["title"]), []).append(_uid(p["id"]))

    adjacency, weights = build_graph([_to_node(p, ids_by_title) for p in candidates], income)
    result = DPDFSSolver().solve(adjacency, weights)

    selected_ids = {n for n in result.selected_ids}
    policy_id = {_uid(p["id"]): p["id"] for p in candidates}
    active = {tuple(sorted((policy_id[a], policy_id[b]))) for a, ts in adjacency.items() for b in ts}

    return {
        "candidate_count": len(candidates),
        "total_benefit": result.total_benefit,
        "selected": [
            {"id": policy_id[n], "title": next(p["title"] for p in candidates if p["id"] == policy_id[n]),
             "benefit": weights[n]}
            for n in result.selected_ids
        ],
        "policies": [
            {
                "id": p["id"], "title": p["title"], "category": p["category"], "district": p.get("district", ""),
                "reject_reason": reasons[p["id"]],
                "weight": weights.get(_uid(p["id"])),
                "selected": _uid(p["id"]) in selected_ids,
            }
            for p in policies
        ],
        "edges": [{"a": a, "b": b, "active": (a, b) in active} for a, b in all_exclusive_pairs(policies)],
    }
