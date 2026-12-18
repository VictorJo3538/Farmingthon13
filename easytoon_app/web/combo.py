"""추천 조합 계산: data.js + data/combo.json -> 묶음별 최적 조합. 외부 호출 없음."""
import json
from datetime import date
from types import SimpleNamespace
from pathlib import Path

from easytoon_app.mwis.roadmap_planner import plan_full_roadmap
from easytoon_app.optimize import _key, _to_node, _uid, optimize

WEB = Path(__file__).resolve().parent
COMBO = WEB.parent / "data" / "combo.json"
SHORT = {"서울특별시": "서울", "충청북도": "충북", "전국": "전국"}


def _short(s):
    return SHORT.get(s, s)


def _load_data():
    t = (WEB / "data.js").read_text(encoding="utf-8")
    return {x["id"]: x for x in json.loads(t[t.index("["):t.rindex("]") + 1])}


def _policy(d, tiers, partners):
    start = (d.get("applyStart") or "")[:10] or None
    end = (d.get("applyEnd") or "")[:10]
    flex = d.get("residency") == "flexible"
    return {
        "id": d["id"], "title": d["name"], "category": d.get("category"), "ask": flex,
        "district": "" if flex else (d.get("sigungu") or ""),
        "super_region": "전국" if flex else _short(d.get("sido") or "전국"),
        "age_min": d.get("ageMin"), "age_max": d.get("ageMax"),
        "income_threshold": d.get("incomeMax"), "income_threshold_min": None,
        "target_unemployed_only": False, "is_supplementary": False,
        "is_active": not end or end >= date.today().isoformat(),
        "confidence": 1.0, "exclusive_with": partners, "tiers": tiers,
        "apply_start": start, "is_open_ended": start is None, "benefit_start_lag_days": 0,
    }


def compute(profile):
    age = int(profile["age"])
    income = profile.get("income")
    region = _short(profile.get("sido") or "서울")
    district = profile.get("sigungu") or ""
    data, cfg = _load_data(), json.loads(COMBO.read_text(encoding="utf-8"))
    pairs = {}
    for e in cfg["exclusive"]:
        pairs.setdefault(e["a"], []).append(e["b"])
        pairs.setdefault(e["b"], []).append(e["a"])
    out = []
    for g in cfg["groups"]:
        mem = [m for m in g["members"] if m in data and m in cfg["benefits"]]
        pols = [_policy(data[m], cfg["benefits"][m]["tiers"],
                        [data[o]["name"] for o in pairs.get(m, []) if o in mem]) for m in mem]
        run = lambda ps: optimize(ps, age, income, False, region, district)
        res = run(pols)
        sel = {s["id"]: s["benefit"] for s in res["selected"]}
        items = []
        for m in mem:
            if m in sel:
                t = cfg["benefits"][m]["tiers"][0]
                items.append({"id": m, "amount": sel[m], "monthly": t["monthly_benefit"],
                              "months": t["duration_months"], "demo": cfg["benefits"][m]["basis"] == "demo",
                              "ask": data[m].get("residency") == "flexible"})
        reasons = {p["id"]: p["reject_reason"] for p in res["policies"]}
        excluded = [{"id": m, "reason": reasons.get(m) or "중복 제한으로 제외"} for m in mem if m not in sel]
        swaps = []
        for m in sel:
            for o in pairs.get(m, []):
                if o not in mem or o in sel:
                    continue
                r2 = run([p for p in pols if p["id"] != m])
                if any(s["id"] == o for s in r2["selected"]):
                    swaps.append({"from": m, "to": o, "total": r2["total_benefit"],
                                  "diff": r2["total_benefit"] - res["total_benefit"]})
        out.append({"id": g["id"], "label": g["label"], "total": res["total_benefit"],
                    "items": items, "excluded": excluded, "swaps": swaps})
    return out


def roadmap(profile):
    """수혜 로드맵: combo.json의 혜택 중 대상인 것만 MWIS 선택 -> 단계별 목록. 외부 호출 없음."""
    age = int(profile["age"])
    income = profile.get("income")
    region = _short(profile.get("sido") or "서울")
    district = profile.get("sigungu") or ""
    data, cfg = _load_data(), json.loads(COMBO.read_text(encoding="utf-8"))
    pairs = {}
    for e in cfg["exclusive"]:
        pairs.setdefault(e["a"], []).append(e["b"])
        pairs.setdefault(e["b"], []).append(e["a"])
    ids = [m for m in cfg["benefits"] if m in data]
    pols = [_policy(data[m], cfg["benefits"][m]["tiers"], [data[o]["name"] for o in pairs.get(m, []) if o in ids])
            for m in ids]
    for p in pols:
        p["apply_start"] = None  # 지난 신청 시작일은 쓰지 않는다(원본은 과거에 수혜가 시작한 것으로 계산한다)
    res = optimize(pols, age, income, False, region, district)
    ok = {p["id"] for p in res["policies"] if p["reject_reason"] is None}
    cand = [p for p in pols if p["id"] in ok]
    by_title = {}
    for p in cand:
        by_title.setdefault(_key(p["title"]), []).append(_uid(p["id"]))
    nodes = []
    for p in cand:
        n = _to_node(p, by_title)
        n.title, n.category, n.is_supplementary, n.situational_condition = p["title"], p["category"], False, None
        nodes.append(n)
    mwis_ids = {_uid(s["id"]) for s in res["selected"]}
    rm = plan_full_roadmap(nodes, mwis_ids, date.today(), income)
    demo = {m: cfg["benefits"][m]["basis"] == "demo" for m in cfg["benefits"]}
    title_demo = {data[m]["name"]: demo[m] for m in ids}
    return {"total": rm.total_benefit, "months": rm.total_months,
            "phases": [{"label": ph.label, "start": ph.phase_start.isoformat(), "end": ph.phase_end.isoformat(),
                        "total": ph.total_benefit,
                        "policies": [{"title": iv.title, "start": iv.benefit_start.isoformat(),
                                      "end": iv.benefit_end.isoformat(), "total": iv.total_benefit,
                                      "monthly": iv.monthly_benefit, "months": iv.duration_months,
                                      "demo": title_demo.get(iv.title, False)} for iv in ph.policies]}
                       for ph in rm.phases],
            "transitions": rm.transitions}
