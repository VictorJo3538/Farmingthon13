"""한 정책의 핵심 필드를 여러 결과 파일에서 나란히 본다.

    python -m easytoon_app.compare_one 315000000269 policies policies_haiku policies_haiku_medium
"""
import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent / "output"
FIELDS = ["age_min", "age_max", "income_type", "income_threshold", "target_unemployed_only",
          "exclusive_with", "condition_tags", "is_supplementary", "confidence", "tiers"]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    pid, files = sys.argv[1], sys.argv[2:]
    data = {}
    for name in files:
        rows = {p["id"]: p for p in json.loads((OUT / f"{name}.json").read_text(encoding="utf-8"))}
        data[name] = rows.get(pid)
    for field in FIELDS:
        print(f"{field}")
        for name, p in data.items():
            print(f"   {name:<22} {p.get(field) if p else '(없음)'}")


if __name__ == "__main__":
    main()
