"""두 전처리 결과(기본: Sonnet policies.json vs Haiku policies_haiku.json)를 필드별로 비교한다.

    python -m easytoon_app.compare            # Sonnet vs Haiku
    python -m easytoon_app.compare a b        # policies_a.json vs policies_b.json (기본 결과는 이름 "")
"""
import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent / "output"
TEXT_FIELDS = ("situational_condition", "benefit_description", "income_standard")
SKIP = set(TEXT_FIELDS) | {"source_url"}


def load(tag: str) -> dict:
    name = f"policies_{tag}.json" if tag else "policies.json"
    return {p["id"]: p for p in json.loads((OUT / name).read_text(encoding="utf-8"))}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    a_tag, b_tag = (sys.argv[1], sys.argv[2]) if len(sys.argv) >= 3 else ("", "haiku")
    a, b = load(a_tag), load(b_tag)
    for pid, pa in a.items():
        pb = b.get(pid)
        print("=" * 64)
        print(pa["title"])
        if pb is None:
            print("  (비교 대상에 없음)")
            continue
        diffs = [k for k in pa if k not in SKIP and pa[k] != pb.get(k)]
        if not diffs:
            print("  핵심 필드 모두 동일")
        for k in diffs:
            print(f"  {k}\n     A: {pa[k]}\n     B: {pb.get(k)}")
        for k in TEXT_FIELDS:
            print(f"  [{k}] 글자수 A={len(pa[k] or '')} / B={len(pb[k] or '')}")


if __name__ == "__main__":
    main()
