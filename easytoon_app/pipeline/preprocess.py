"""1단계 전처리: API 원본 1건 -> (LLM) -> PolicySchema 검증 -> data/refresh/policies.json.

import할 때는 아무것도 호출하지 않는다. LLM 클라이언트는 make_caller()에서만, API_ENABLED를 확인한 뒤 만든다.
"""
import hashlib
import html
import json
import os
import re
from pathlib import Path

from pydantic import ValidationError

import easytoon_app
from easytoon_app.fetch import SIDO_PREFIXES
from easytoon_app.prompt_assets import COMMON, SOURCE_BLOCKS, USER_TEMPLATES
from easytoon_app.schema import PolicySchema

SOURCES = ("gov24", "bokjiro_local", "bokjiro_national")
OUT_PATH = Path(__file__).resolve().parent.parent / "data" / "refresh" / "policies.json"
CACHE_PATH = OUT_PATH.with_name("call_cache.json")
MAX_TOKENS = 3000
MAX_CHARS = 4000
MAX_ATTEMPTS = 2
MAX_CONSECUTIVE_FAIL = 3
DEFAULT_LIMIT = 5
REQUIRED = {"title", "category", "benefit_type"}
FIXED_KEYS = {"id", "district", "title", "host_org", "super_region", "source_url"}


class ApiAbort(Exception):
    """API 오류: 즉시 전체 중단."""


# ---------- 입력 정리 ----------
def _s(v) -> str:
    return "" if v is None else str(v).strip()


def short_region(name: str) -> str:
    name = _s(name)
    for prefix, short in SIDO_PREFIXES.items():
        if name.startswith(prefix):
            return short
    return "미상"


def _values(source: str, raw: dict) -> dict:
    """프롬프트 템플릿 {항목}에 들어갈 값."""
    if source == "gov24":
        extra = raw.get("extra") or {}
        pairs = {"서비스명": "name", "소관기관명": "host_org", "서비스분야": "service_field",
                 "서비스목적요약": "summary", "지원대상": "target", "선정기준": "criteria",
                 "지원내용": "benefit", "지원유형": "support_type", "신청방법": "apply_method",
                 "신청기한": "apply_deadline"}
        v = {k: _s(raw.get(e)) for k, e in pairs.items()}
        v["사용자구분"] = _s(extra.get("사용자구분")) if isinstance(extra, dict) else ""
        return v
    if source == "bokjiro_local":
        return {k: _s(x) for k, x in {**(raw.get("list_item") or {}), **(raw.get("detail") or {})}.items()
                if not isinstance(x, (dict, list))}
    d = {k: x for k, x in raw.items()}
    lst = d.get("applmetList")
    if isinstance(lst, dict):
        lst = [lst]
    if isinstance(lst, list):
        d["applmetNm"] = ", ".join(_s(i.get("servSeDetailNm")) for i in lst
                                   if isinstance(i, dict) and _s(i.get("servSeDetailNm")))
    return {k: html.unescape(_s(x)) for k, x in d.items() if not isinstance(x, (dict, list))}


def build_prompt(source: str, raw: dict) -> tuple[str, str]:
    """(시스템, 사용자). 값이 빈 줄은 빼고 사용자 메시지를 4,000자에서 자른다."""
    vals = _values(source, raw)
    lines = []
    for line in USER_TEMPLATES[source].split("\n"):
        keys = re.findall(r"\{([^}]+)\}", line)
        if keys and not any(vals.get(k) for k in keys):
            continue
        lines.append(re.sub(r"\{([^}]+)\}", lambda m: vals.get(m.group(1), ""), line))
    return COMMON + "\n\n" + SOURCE_BLOCKS[source], "\n".join(lines)[:MAX_CHARS]


def _overview(source: str, raw: dict) -> str:
    v = _values(source, raw)
    return {"gov24": v.get("서비스목적요약"), "bokjiro_local": v.get("servDgst"),
            "bokjiro_national": v.get("wlfareInfoOutlCn")}[source] or ""


def fixed_fields(source: str, raw: dict) -> dict:
    """코드가 채우는 값(LLM보다 우선)."""
    if source == "gov24":
        host = _s(raw.get("host_org"))
        district = host.split()[-1] if raw.get("org_type") == "시군구" and host else ""
        return {"id": _s(raw.get("id")), "title": _s(raw.get("name")), "host_org": host[:100],
                "super_region": _s(raw.get("super_region")) or "전국", "district": district,
                "source_url": _s(raw.get("source_url")) or None}
    if source == "bokjiro_local":
        d, li = raw.get("detail") or {}, raw.get("list_item") or {}
        return {"id": _s(d.get("servId")), "title": _s(d.get("servNm")),
                "host_org": _s(d.get("bizChrDeptNm"))[:100],
                "super_region": short_region(d.get("ctpvNm") or li.get("ctpvNm")),
                "district": _s(d.get("sggNm") or li.get("sggNm")),
                "source_url": _s(li.get("servDtlLink")) or None}
    v = _values(source, raw)
    return {"id": v.get("servId", ""), "title": v.get("servNm", ""), "host_org": v.get("jurMnofNm", "")[:100],
            "super_region": "전국", "district": "", "source_url": v.get("servDtlLink") or None}


# ---------- 검증 ----------
def validate(data: dict, fixed: dict, overview: str) -> dict:
    """PolicySchema 검증. 선택 항목 오류는 그 항목만 버린다. 필수 항목 오류는 ValueError."""
    d = {k: v for k, v in data.items() if v is not None and k not in ("id", "district")}
    d.update({k: v for k, v in fixed.items() if k not in ("id", "district")})
    if not d.get("tiers") and not d.get("benefit_description"):
        d["benefit_description"] = overview[:120] or "상세 내용은 원문 참고"
    for _ in range(8):
        try:
            p = PolicySchema.model_validate(d)
            return {"id": fixed["id"], "district": fixed["district"], **p.model_dump(mode="json")}
        except ValidationError as e:
            drop = set()
            for err in e.errors():
                loc, msg = err["loc"], err["msg"]
                if loc and loc[0] in REQUIRED:
                    raise ValueError(f"필수 항목 오류: {loc[0]}") from e
                if loc:
                    drop.add(loc[0])
                elif "benefit_description" in msg:
                    d["benefit_description"] = overview[:120] or "상세 내용은 원문 참고"
                elif "age_min" in msg:
                    drop |= {"age_min", "age_max"}
                elif "apply_start" in msg:
                    drop |= {"apply_start", "apply_end"}
                else:
                    raise ValueError(msg) from e
            for k in drop:
                d.pop(k, None)
    raise ValueError("검증을 끝내지 못했습니다.")


# ---------- 알고리즘 입력 변환 (저장 원본은 유지) ----------
def to_optimize_input(rec: dict) -> dict:
    p = json.loads(json.dumps(rec))
    if p.get("income_type") == "annual_salary":
        p["income_threshold"] = p["income_threshold_min"] = None
        if len(p["tiers"]) > 1:
            low = min(p["tiers"], key=lambda t: t["monthly_benefit"])
            p["tiers"] = [{**low, "max_income_ratio": None}]
        p["income_note"] = "소득 확인 필요"
    return p


# ---------- 호출 ----------
def make_caller():
    """실제 LLM 호출 함수. API_ENABLED가 False면 클라이언트를 만들지 않고 예외."""
    if not easytoon_app.API_ENABLED:
        raise RuntimeError("API 호출이 꺼져 있습니다(API_ENABLED=False).")
    from easytoon_app import llm_client
    import asyncio
    key = os.environ.get("LLM_API_KEY", "")
    llm_client.make_client(key)  # 설정 오류는 첫 호출 전에 드러낸다

    def call(system: str, user: str):
        opts = {**llm_client.completion_options(), "max_tokens": MAX_TOKENS}

        async def once():  # asyncio.run마다 루프가 새로 생기므로 클라이언트도 새로 만든다
            async with llm_client.make_client(key).with_options(max_retries=0) as client:
                return await client.chat.completions.create(
                    messages=[{"role": "system", "content": system}, {"role": "user", "content": user}], **opts)

        resp = asyncio.run(once())
        u = getattr(resp, "usage", None)  # 토큰 누적(반환 형식은 그대로)
        call.usage["in"] += getattr(u, "prompt_tokens", 0) or 0
        call.usage["out"] += getattr(u, "completion_tokens", 0) or 0
        c = resp.choices[0]
        return c.message.content or "", c.finish_reason
    call.usage = {"in": 0, "out": 0}
    return call


def _load(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def run(items: list[tuple[str, dict]], caller, limit: int = DEFAULT_LIMIT,
        out_path: Path = OUT_PATH, cache_path: Path | None = None) -> dict:
    """items = [(source, raw)]. 호출 상한: 항목 limit개 x 항목당 2회."""
    out_path = Path(out_path)
    cache_path = Path(cache_path) if cache_path else out_path.with_name("call_cache.json")
    saved = _load(out_path, [])
    cache = _load(cache_path, {})
    rep = {"calls": 0, "saved": [], "skipped": [], "failed": [], "aborted": None}
    fails = 0
    for source, raw in items[:limit]:
        fixed = fixed_fields(source, raw)
        system, user = build_prompt(source, raw)
        h = hashlib.sha256((system + "\n" + user).encode()).hexdigest()
        if cache.get(h) and any(r["id"] == cache[h] for r in saved):
            rep["skipped"].append(fixed["id"])
            continue
        rec, err = None, ""
        for _ in range(MAX_ATTEMPTS):
            try:
                rep["calls"] += 1
                text, finish = caller(system, user)
            except Exception as e:  # API 오류는 즉시 전체 중단
                rep["aborted"] = f"API 오류: {type(e).__name__}"
                break
            if finish == "length":
                err = "출력 잘림(length)"
                break
            try:
                from easytoon_app.llm_client import parse_json
                data = parse_json(text)
                if not isinstance(data, dict):
                    raise ValueError("JSON 객체가 아님")
                rec = validate(data, fixed, _overview(source, raw))
                break
            except (ValueError, ValidationError) as e:
                err = str(e)[:80]
        if rep["aborted"]:
            break
        if rec is None:
            rep["failed"].append((fixed["id"], err))
            fails += 1
            if fails >= MAX_CONSECUTIVE_FAIL:
                rep["aborted"] = "연속 3건 실패"
                break
            continue
        fails = 0
        saved = [r for r in saved if r["id"] != rec["id"]] + [rec]
        cache[h] = rec["id"]
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(saved, ensure_ascii=False, indent=2), encoding="utf-8")
        cache_path.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
        rep["saved"].append(rec["id"])
    return rep
