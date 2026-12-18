"""documents·conditions의 evidence가 원본 detail 문자열 안에 그대로 있는지 검사한다."""
import json
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data"
GROUPS = ("재학 상태", "취업 상태", "가구 형태", "주거 형태")


def strings(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, dict):
        for x in v.values():
            yield from strings(x)
    elif isinstance(v, list):
        for x in v:
            yield from strings(x)


def main():
    cur = json.load(open(DATA / "curation.json", encoding="utf-8-sig"))
    raws = {}
    for p in DATA.glob("bokjiro/*/*.json"):
        d = json.load(open(p, encoding="utf-8-sig"))["detail"]
        raws[d["servId"]] = list(strings(d))
    bad = 0
    n = 0
    for sid, c in cur.items():
        for kind in ("documents", "conditions"):
            if kind not in c:
                print("키 없음", sid, kind); bad += 1; continue
            for it in c[kind]:
                n += 1
                if kind == "conditions" and it["group"] not in GROUPS:
                    print("묶음 이름 오류", sid, it); bad += 1
                if not any(it["evidence"] in s for s in raws.get(sid, [])):
                    print("근거 문장 없음", sid, it); bad += 1
    print(f"검사 {n}건, 실패 {bad}건")
    sys.exit(1 if bad else 0)


main()
