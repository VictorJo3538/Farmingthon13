"""추천 조합 검증. 실행: python easytoon_app/web/tests/check_combo.py"""
import json
import sys
from datetime import date
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WEB))
sys.path.insert(0, str(WEB.parent.parent))
import combo  # noqa: E402

cfg = json.loads(combo.COMBO.read_text(encoding="utf-8"))
data = combo._load_data()
g = combo.compute({"age": 23, "income": None, "sido": "서울특별시", "sigungu": ""})
assert len(g) == 3, len(g)
pairs = {frozenset((e["a"], e["b"])) for e in cfg["exclusive"]}
for x in g:
    ids = {i["id"] for i in x["items"]}
    assert not any(p <= ids for p in pairs), x["id"]
    assert x["total"] == sum(i["amount"] for i in x["items"]), x["id"]
    assert all(s["diff"] <= 0 for s in x["swaps"]), x["id"]
    for i in x["items"]:
        end = (data[i["id"]].get("applyEnd") or "")[:10]
        assert not end or end >= date.today().isoformat(), i["id"]
    print(x["label"], x["total"], [i["id"] for i in x["items"]], [e["id"] for e in x["excluded"]], x["swaps"])
print("OK")
