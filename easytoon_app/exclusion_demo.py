"""
중복 수급 불가(배타 관계) 동작 확인 + 시각화. 외부 패키지·DB·API 호출이 필요 없다(표준 라이브러리만 사용).

파밍톤 폴더에서 실행한다.
    python -m easytoon_app.exclusion_demo            # 실행하고 터미널에 결과 출력, HTML 저장
    python -m easytoon_app.exclusion_demo --open     # 위에 더해 브라우저로 바로 열기

입력: easytoon_app/test_data/policies.json  (정답 데이터)
      easytoon_app/test_data/expected.json  (라벨·배타 쌍·기대 결과)
출력: easytoon_app/output/exclusion_graph.html
"""
import argparse
import json
import sys
import webbrowser
from datetime import date
from pathlib import Path

from easytoon_app.optimize import optimize

HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / "test_data"
OUT_PATH = HERE / "output" / "exclusion_graph.html"


def run_cases(policies: list[dict], expected: dict) -> list[dict]:
    cases = []
    for case in expected["cases"]:
        result = optimize(policies, **case["args"])
        got = {s["id"] for s in result["selected"]}
        ok = got == set(case["selected"]) and result["total_benefit"] == case["total_benefit"]
        cases.append({
            "name": case["name"], "args": case["args"], "result": result,
            "expected": {"selected": case["selected"], "total_benefit": case["total_benefit"]}, "ok": ok,
        })
    return cases


def print_cases(cases: list[dict], labels: dict[str, str]) -> None:
    for c in cases:
        print("=" * 72)
        print(f"[{c['name']}] 만 {c['args']['age']}세 · 중위소득 {c['args']['income']}% · {c['args']['district']}")
        print("=" * 72)
        for p in c["result"]["policies"]:
            state = "선택됨   " if p["selected"] else ("제외됨   " if p["reject_reason"] is None else "후보 아님")
            money = f"{p['weight']:>10,}원" if p["reject_reason"] is None else " " * 11
            why = f"  ← {p['reject_reason']}" if p["reject_reason"] else ""
            print(f"  {state} {money}  {p['title']} ({labels.get(p['id'], '')}){why}")
        titles = {p["id"]: p["title"] for p in c["result"]["policies"]}
        for e in c["result"]["edges"]:
            kind = "중복 수급 불가" if e["active"] else "관계 있음, 한쪽이 후보 아님"
            print(f"  ✕ {titles[e['a']]}  ↔  {titles[e['b']]}   [{kind}]")
        print(f"  총 수혜액 {c['result']['total_benefit']:,}원 (기대 {c['expected']['total_benefit']:,}원)"
              f" → {'통과 ✓' if c['ok'] else '실패 ✗'}\n")


def build_html(cases: list[dict], labels: dict[str, str]) -> str:
    data = {"cases": cases, "labels": labels, "today": date.today().isoformat()}
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return (HERE / "exclusion_template.html").read_text(encoding="utf-8").replace("__DATA__", payload)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser()
    parser.add_argument("--open", action="store_true", help="저장한 HTML을 브라우저로 연다")
    args = parser.parse_args()

    policies = json.loads((DATA_DIR / "policies.json").read_text(encoding="utf-8"))
    expected = json.loads((DATA_DIR / "expected.json").read_text(encoding="utf-8"))

    cases = run_cases(policies, expected)
    print_cases(cases, expected["labels"])

    OUT_PATH.parent.mkdir(exist_ok=True)
    OUT_PATH.write_text(build_html(cases, expected["labels"]), encoding="utf-8")
    print(f"시각화 저장: {OUT_PATH}")
    if args.open:
        webbrowser.open(OUT_PATH.as_uri())

    if not all(c["ok"] for c in cases):
        sys.exit(1)


if __name__ == "__main__":
    main()
