"""
청년 혜택 API 수집 → 돈다바짜 LLM 전처리 → 알고리즘 입력 JSON(policies.json).

파밍톤 폴더에서 실행한다.
    python -m easytoon_app.run --fetch-only      # 수집만 (LLM 호출 없음)
    python -m easytoon_app.run --limit 5         # 5건만 전처리 (크레딧 절약, 기본값)
    python -m easytoon_app.run --match 월세      # 이름·개요·지원내용에 단어가 있는 것만
    python -m easytoon_app.run --all             # 전체
    python -m easytoon_app.show                  # API 원문과 전처리 결과를 함께 보기

전처리 프롬프트·스키마·LLM 클라이언트는 돈다바짜(dondabazza_ref/etl)에서 복사해 온 것(prompt.py, schema.py, llm_client.py)이다.
그래서 결과 JSON이 돈다바짜 알고리즘(PolicySchema)과 같은 형식이다.
"""
import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

from dotenv import load_dotenv  # noqa: E402

# 키는 easytoon_app/.env를 먼저 보고, 없으면 기존 dondabazza_ref/.env를 읽는다(키 파일은 복사하지 않았다).
load_dotenv(HERE / ".env")
load_dotenv(HERE.parent / "dondabazza_ref" / ".env")

from easytoon_app import API_ENABLED  # noqa: E402
from easytoon_app.schema import PolicySchema  # noqa: E402
from easytoon_app.fetch import BenefitRecord, fetch_youth_benefits  # noqa: E402
from easytoon_app.normalize import normalize_batch  # noqa: E402

OUT = HERE / "output"
RAW_PATH = OUT / "benefit_raw.json"
POLICIES_PATH = OUT / "policies.json"
SETS_PATH = OUT / "benefit_sets.json"
CHECKPOINT_PATH = OUT / "checkpoint.json"


def _read(path: Path) -> list:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def _write(path: Path, data: list) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def save_sets() -> int:
    """API 원본과 전처리 결과를 id로 묶어 benefit_sets.json에 저장한다. 전처리된 건만 담는다."""
    raw = {r["id"]: r for r in _read(RAW_PATH)}
    sets = [
        {"id": p["id"], "raw": raw[p["id"]], "processed": p}
        for p in _read(POLICIES_PATH) if p["id"] in raw
    ]
    _write(SETS_PATH, sets)
    return len(sets)


def to_policy(record: BenefitRecord, schema: PolicySchema) -> dict:
    """API가 확정해 주는 값은 LLM 결과 대신 API 값을 쓴다."""
    fixed = schema.model_copy(update={
        "source_url": record.source_url,
        "host_org": record.host_org[:100],
        "super_region": record.super_region,
    })
    # 구청 소관이면 마지막 단어가 시군구 (예: "서울특별시 강서구" → "강서구"). 시도 전체 대상이면 "".
    district = record.host_org.split()[-1] if record.org_type == "시군구" else ""
    return {"id": record.id, "district": district, **fixed.model_dump(mode="json")}


async def load_records(refetch: bool) -> list[BenefitRecord]:
    saved = [BenefitRecord(**r) for r in _read(RAW_PATH)]
    if saved and (not refetch or not API_ENABLED):
        print(f"[수집] 저장된 원본 {len(saved)}건 사용" + (" (새로 받으려면 --refetch)" if API_ENABLED else " (API 호출 꺼짐)"))
        return saved
    records = await fetch_youth_benefits()
    _write(RAW_PATH, [r.to_dict() for r in records])
    print(f"[수집] 청년 혜택 {len(records)}건 저장 (서울·전국만)")
    return records


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch-only", action="store_true")
    parser.add_argument("--refetch", action="store_true")
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--match")
    parser.add_argument("--tag", help="결과를 policies_<tag>.json, checkpoint_<tag>.json에 따로 저장 (모델 비교용)")
    args = parser.parse_args()

    global POLICIES_PATH, CHECKPOINT_PATH
    if args.tag:
        POLICIES_PATH = OUT / f"policies_{args.tag}.json"
        CHECKPOINT_PATH = OUT / f"checkpoint_{args.tag}.json"

    OUT.mkdir(exist_ok=True)
    records = await load_records(args.refetch)
    if args.fetch_only:
        return

    if not API_ENABLED:
        print(f"[전처리] API 호출이 꺼져 있어 건너뜁니다. 저장된 전처리 결과 {len(_read(POLICIES_PATH))}건")
        return

    api_key = os.environ.get("LLM_API_KEY")
    if not api_key:
        sys.exit("dondabazza_ref/.env의 LLM_API_KEY가 비어 있습니다.")

    if args.match:
        records = [r for r in records if args.match in f"{r.name} {r.summary} {r.benefit}"]
    if not args.all:
        records = records[: args.limit]

    print(f"[전처리] {len(records)}건")
    schemas, exhausted = await normalize_batch(
        [(r.to_text(), r.source_url, r.name) for r in records],
        api_key=api_key, concurrency=2, checkpoint_path=str(CHECKPOINT_PATH),
    )
    done = [to_policy(r, s) for r, s in zip(records, schemas) if s is not None]

    saved = {p["id"]: p for p in _read(POLICIES_PATH)}
    saved.update({p["id"]: p for p in done})
    _write(POLICIES_PATH, list(saved.values()))

    print(f"  → 성공 {len(done)}건, 실패 {len(records) - len(done)}건, 누적 {len(saved)}건")
    if not args.tag:  # 모델 비교용(--tag) 실행은 세트 파일을 건드리지 않는다
        print(f"  → 세트 {save_sets()}건 저장: {SETS_PATH.name}")
    if exhausted:
        print("  ⚠ 크레딧 부족으로 중단됨")


if __name__ == "__main__":
    asyncio.run(main())
