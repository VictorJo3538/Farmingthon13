"""
기존 프론트(ExclusionGraphPage)를 DB·Supabase 없이 돌리기 위한 목 백엔드. 표준 라이브러리만 쓴다.

    python -m easytoon_app.mock_backend        # http://127.0.0.1:8000

  GET /policies/?limit=&skip=   dondabazza_ref/backend의 PolicyResponse와 같은 모양으로 test_data/policies.json을 내려준다.
                                exclusive_with는 정책명이 아니라 정책 id 목록이다(실제 DB와 같다).
  GET /mock/cases               사례별 최적 조합 결과. 프론트의 selectedSubsidies({id: true})로 쓴다.
"""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from easytoon_app.optimize import _key, optimize

HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / "test_data"
HOST, PORT = "127.0.0.1", 8000


def _load(name: str):
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


def policy_responses() -> list[dict]:
    """test_data/policies.json → 백엔드 PolicyResponse 모양."""
    policies = _load("policies.json")
    records = {r["id"]: r for r in _load("records.json")}
    ids_by_title: dict[str, list[str]] = {}
    for p in policies:
        ids_by_title.setdefault(_key(p["title"]), []).append(p["id"])

    out = []
    for p in policies:
        rec = records.get(p["id"], {})
        out.append({
            "id": p["id"],
            "title": p["title"],
            "category": p["category"],
            "benefit_type": p["benefit_type"],
            "host_org": p["host_org"],
            "super_region": p["super_region"],
            "age_min": p["age_min"],
            "age_max": p["age_max"],
            "income_standard": None,
            "income_threshold": p["income_threshold"],
            "income_threshold_min": p["income_threshold_min"],
            "parent_income_threshold": None,
            "income_type": "none",
            # test_data/policies.json에는 설명이 없어 API 원문의 개요를 쓴다.
            "benefit_description": (rec.get("summary") or rec.get("benefit") or "")[:200] or None,
            "benefit_start_lag_days": p["benefit_start_lag_days"],
            "apply_start": p["apply_start"],
            "apply_end": None,
            "is_open_ended": p["is_open_ended"],
            "is_active": p["is_active"],
            "is_supplementary": p["is_supplementary"],
            "target_unemployed_only": p["target_unemployed_only"],
            "situational_condition": None,
            "exclusive_with": [i for name in p["exclusive_with"] for i in ids_by_title.get(_key(name), []) if i != p["id"]],
            "exclusive_scope": "lifetime",
            "condition_tags": [],
            "confidence": p["confidence"],
            "source_url": p["source_url"],
            "tiers": p["tiers"],
            "resolved_tier": None,
        })
    return out


def case_results() -> list[dict]:
    policies, expected = _load("policies.json"), _load("expected.json")
    results = []
    for case in expected["cases"]:
        res = optimize(policies, **case["args"])
        selected = {s["id"] for s in res["selected"]}
        results.append({
            "name": case["name"],
            "args": case["args"],
            "selectedSubsidies": {pid: True for pid in selected},
            "total_benefit": res["total_benefit"],
            "ok": selected == set(case["selected"]) and res["total_benefit"] == case["total_benefit"],
        })
    return results


class Handler(BaseHTTPRequestHandler):
    def _send(self, status: int, body) -> None:
        payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.end_headers()

    def do_GET(self) -> None:
        url = urlparse(self.path)
        query = parse_qs(url.query)
        if url.path.rstrip("/") == "/policies":
            skip = int(query.get("skip", ["0"])[0])
            limit = int(query.get("limit", ["10"])[0])
            self._send(200, policy_responses()[skip: skip + limit])
        elif url.path.rstrip("/") == "/mock/cases":
            self._send(200, case_results())
        else:
            self._send(404, {"detail": "목 백엔드에 없는 주소입니다."})

    def log_message(self, fmt, *args) -> None:
        print("  ", fmt % args)


if __name__ == "__main__":
    print(f"목 백엔드 실행: http://{HOST}:{PORT}  (끄려면 Ctrl+C)")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
