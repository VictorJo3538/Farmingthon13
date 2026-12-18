"""
API로 받아온 원문과 LLM이 전처리한 JSON을 나란히 보여준다. 저장된 파일만 읽으므로 크레딧을 쓰지 않는다.

    python -m easytoon_app.show                 # 전처리한 공고 전부(최대 3건)
    python -m easytoon_app.show --match 저축    # 이름에 단어가 있는 공고
    python -m easytoon_app.show --limit 10
"""
import argparse
import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent / "output"


def load(name: str) -> list[dict]:
    path = OUT / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def show(record: dict, policy: dict) -> None:
    print("\n" + "=" * 70)
    print(f"{record['name']}  ({record['id']})")
    print("=" * 70)

    print("\n[1] API로 받아온 정보")
    for label, key in [
        ("주관기관", "host_org"), ("지역", "super_region"), ("서비스분야", "service_field"),
        ("개요", "summary"), ("지원대상", "target"), ("선정기준", "criteria"),
        ("지원내용", "benefit"), ("지원유형", "support_type"), ("신청기한", "apply_deadline"),
        ("신청방법", "apply_method"), ("원문 링크", "source_url"),
    ]:
        if record.get(key):
            print(f"\n- {label}\n{record[key]}")

    print("\n[2] LLM 전처리 결과: 돈다바짜 알고리즘용 JSON")
    print(json.dumps(policy, ensure_ascii=False, indent=2))


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser()
    parser.add_argument("--match", default="")
    parser.add_argument("--limit", type=int, default=3)
    args = parser.parse_args()

    records = load("benefit_raw.json")
    if not records:
        sys.exit("받아온 정보가 없습니다. python -m easytoon_app.run --fetch-only 를 먼저 실행해 주세요.")
    policies = {p["id"]: p for p in load("policies.json")}

    matched = [r for r in records if r["id"] in policies and args.match in r["name"]]
    for record in matched[: args.limit]:
        show(record, policies[record["id"]])

    print(f"\n받아온 청년 혜택 {len(records)}건 · 전처리 완료 {len(policies)}건 "
          f"· 이번에 표시 {min(len(matched), args.limit)}/{len(matched)}건")


if __name__ == "__main__":
    main()
