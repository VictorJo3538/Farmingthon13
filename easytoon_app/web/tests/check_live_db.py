"""새로고침(live.refresh) 검증: 가짜 수집·가짜 LLM·가짜 크레딧, 외부 호출 없음. 실행: python easytoon_app/web/tests/check_live_db.py"""
import json
import sys
import tempfile
from functools import partial
from pathlib import Path
from types import SimpleNamespace

WEB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WEB))
sys.path.insert(0, str(WEB.parent.parent))
import live  # noqa: E402
import livedb  # noqa: E402
import easytoon_app  # noqa: E402
from easytoon_app import credits  # noqa: E402

import os  # noqa: E402
os.environ["DATA_GO_KR_KEY"] = "fake"
easytoon_app.API_ENABLED = True
tmp = Path(tempfile.mkdtemp()) / "t.db"
db = SimpleNamespace(**{n: partial(getattr(livedb, n), path=tmp) for n in ("reset", "upsert", "get", "all_items")})
db.reset()
assert db.all_items() == []

body = {"v": "A"}


def fake_fetch(sid, key):
    return {"서비스ID": sid, "서비스명": "이름" + sid, "소관기관명": "기관", "서비스목적": body["v"], "지원대상": "청년",
            "선정기준": "", "지원내용": "내용", "지원유형": "현금", "신청방법": "온라인", "신청기한": "상시"}


class Caller:
    def __init__(self):
        self.usage = {"in": 0, "out": 0}
        self.n = 0
        self.bad = set()

    def __call__(self, system, user):
        self.n += 1
        self.usage["in"] += 10
        self.usage["out"] += 5
        if any(b in user for b in self.bad):
            return "not json", "stop"
        return json.dumps({"category": "finance", "benefit_type": "subsidy", "income_type": "median_pct",
                           "income_threshold": 120, "target_unemployed_only": False, "is_open_ended": False,
                           "is_supplementary": False, "confidence": 0.9, "age_min": 20, "age_max": 30,
                           "apply_start": "2026-01-01", "apply_end": "2026-12-31",
                           "benefit_description": "전처리 요약", "tiers": []}), "stop"


seq = iter([(3000.0, 3000.0 + 0), (2990.0, 3000.0)] * 5)
credits.get_credits = lambda: next(seq)  # 가짜 크레딧
logs = []

# 1회차: 5건 모두 새 항목
c = Caller()
failed, calls = live.refresh(db, c, fetch=fake_fetch, log=logs.append)
assert calls == 5 and not failed, calls
rows = db.all_items()
assert len(rows) == 5 and all(r["source_hash"] for r in rows)
it = rows[0]["item"]
assert (it["ageMin"], it["ageMax"], it["applyEnd"], it["summary"]) == (20, 30, "2026-12-31", "전처리 요약")
assert logs[0] == "[수집] 5/5건" and "호출 5회 · 입력 50 / 출력 25" in logs[1] and logs[2] == "[DB] 5건 저장"
assert logs[3] == "[크레딧] 이번 사용 10.00 · 남음 2,990.00 / 3,000.00", logs[3]

# 2회차: 원문 같음 -> LLM 0회
logs.clear(); c2 = Caller()
_, calls = live.refresh(db, c2, fetch=fake_fetch, log=logs.append)
assert calls == 0 and c2.n == 0 and len(db.all_items()) == 5
assert "호출 0회" in logs[1]

# 3회차: 원문이 바뀌고 1건은 전처리 실패 -> 5건 재처리, 실패 1건은 해시 비움 + to_item 값 유지
body["v"] = "B"; c3 = Caller(); c3.bad = {"149200005023"}
credits.get_credits = lambda: None  # 크레딧 조회 실패에도 성공
_, calls = live.refresh(db, c3, fetch=fake_fetch, log=logs.append)
bad = db.get("LIVE_149200005023")
assert bad["source_hash"] == "" and bad["item"]["ageMin"] == 15 and bad["item"]["summary"] == "B"
assert db.get("LIVE_161300000088")["source_hash"] != ""
assert logs[-1] == "[크레딧] 조회 실패"
# 4회차: 실패했던 항목만 다시 시도
c4 = Caller(); _, calls = live.refresh(db, c4, fetch=fake_fetch, log=logs.append)
assert calls == 1 and db.get("LIVE_149200005023")["source_hash"] != ""

# 응답 읽기 / reset
r = live.read(db)
assert len(r["items"]) == 5 and r["fetchedAt"]
db.reset(); assert live.read(db) == {"items": [], "fetchedAt": None}
print("check_live_db 통과")
