"""2단계 수집: gov24 + 복지로(지자체·중앙부처, 청년 lifeArray=004) -> data/refresh/raw_*.json.

import할 때는 호출하지 않는다. HTTP는 get_xml()에서 호출 직전마다 API_ENABLED를 확인한다.
저장 형식은 preprocess.run()의 items 형식 (source, raw)에 그대로 들어간다.
기존 data/bokjiro/, output/은 건드리지 않는다.
"""
import asyncio
import json
import os
import xml.etree.ElementTree as ET
from pathlib import Path

import easytoon_app

BASE = "https://apis.data.go.kr/B554287"
LOCAL_BASE = f"{BASE}/LocalGovernmentWelfareInformations"
NATIONAL_BASE = f"{BASE}/NationalWelfareInformationsV001"
LIFE_YOUTH = "004"
REGIONS = ("서울특별시", "충청북도")
PAGE_SIZE = 100
MAX_DETAIL = 20       # 한 번에 상세 조회 최대
MAX_LIST_PAGES = 5    # 목록 조회 쪽수 상한(조회 1건당)
REFRESH = Path(__file__).resolve().parent.parent / "data" / "refresh"
LINK = "https://www.bokjiro.go.kr/ssis-tbu/twataa/wlfareInfo/moveTWAT52011M.do?wlfareInfoId={}&wlfareInfoReldBztpCd={}"


class CollectAbort(RuntimeError):
    """호출 제한 초과·인증 오류. 즉시 중단."""


# ---------- HTTP / 파싱 ----------
def parse_response(status: int, content: bytes) -> ET.Element:
    if status in (401, 403, 429):
        raise CollectAbort(f"HTTP {status} (인증 오류 또는 호출 제한)")
    if status != 200:
        raise RuntimeError(f"HTTP {status}")
    try:
        root = ET.fromstring(content)
    except ET.ParseError:
        raise RuntimeError("XML 해석 실패") from None
    code = root.findtext("resultCode")
    if code is not None and code != "0":
        msg = (root.findtext("resultMessage") or "") + (root.findtext(".//returnAuthMsg") or "")
        if root.find(".//returnAuthMsg") is not None or "LIMITED" in msg or "KEY" in msg.upper():
            raise CollectAbort(f"API 인증/제한 오류 {code}")
        raise RuntimeError(f"API 오류 {code}")
    return root


def get_xml(url: str, params: dict) -> ET.Element:
    """실제 호출 1회(재시도 없음). 오류 메시지에 인증키를 넣지 않는다."""
    if not easytoon_app.API_ENABLED:
        raise RuntimeError("API 호출이 꺼져 있습니다(API_ENABLED=False).")
    key = os.environ.get("DATA_GO_KR_KEY")
    if not key:
        raise RuntimeError("DATA_GO_KR_KEY가 없습니다.")
    import httpx
    try:
        r = httpx.get(url, params={"serviceKey": key, **params}, timeout=30.0)
    except httpx.HTTPError as e:
        raise RuntimeError(f"호출 실패: {type(e).__name__}") from None
    return parse_response(r.status_code, r.content)


def _to_dict(node: ET.Element) -> dict:
    """XML 요소 -> dict. 하위 요소가 있으면 dict, 같은 태그가 여러 번이면 list."""
    out: dict = {}
    for c in node:
        v = _to_dict(c) if len(c) else (c.text or "").replace("\r", "\n").strip()
        if c.tag in out:
            if not isinstance(out[c.tag], list):
                out[c.tag] = [out[c.tag]]
            out[c.tag].append(v)
        else:
            out[c.tag] = v
    return out


# ---------- 저장 ----------
def load_store(name: str, refresh: Path = REFRESH) -> dict:
    try:
        return json.loads((Path(refresh) / f"raw_{name}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_store(name: str, store: dict, refresh: Path = REFRESH) -> None:
    Path(refresh).mkdir(parents=True, exist_ok=True)
    (Path(refresh) / f"raw_{name}.json").write_text(json.dumps(store, ensure_ascii=False, indent=2), encoding="utf-8")


def bundled_ids(refresh: Path = REFRESH) -> set[str]:
    """화면에 이미 들어 있는 data/bokjiro/의 servId. 다시 상세 조회·전처리하지 않는다."""
    return {p.stem for p in (Path(refresh).parent / "bokjiro").glob("*/*.json")}


def items_for_preprocess(refresh: Path = REFRESH) -> list[tuple[str, dict]]:
    skip = bundled_ids(refresh)
    return [(src, raw) for src, name in (("gov24", "gov24"), ("bokjiro_local", "local"), ("bokjiro_national", "national"))
            for sid, raw in load_store(name, refresh).items() if sid not in skip]


# ---------- 수집 ----------
def list_items(getter, url: str, params: dict) -> list[dict]:
    items: list[dict] = []
    for page in range(1, MAX_LIST_PAGES + 1):
        root = getter(url, {**params, "pageNo": page, "numOfRows": PAGE_SIZE})
        rows = [_to_dict(i) for i in root.findall("servList")]
        items.extend(rows)
        if not rows or len(items) >= int(root.findtext("totalCount") or 0):
            break
    return list({i["servId"]: i for i in items if i.get("servId")}.values())


def collect_welfare(getter=get_xml, refresh: Path = REFRESH, max_detail: int = MAX_DETAIL) -> dict:
    """목록 조회 후 저장 안 된 항목만 상세 조회(최대 max_detail건). 인증/제한 오류는 즉시 중단."""
    local, national = load_store("local", refresh), load_store("national", refresh)
    skip = bundled_ids(refresh)
    rep = {"detail_calls": 0, "new_local": 0, "new_national": 0, "failed": [], "pending": 0, "aborted": None}
    try:
        nat_list = [i for i in list_items(getter, f"{NATIONAL_BASE}/NationalWelfarelistV001",
                                          {"callTp": "L", "srchKeyCode": "001", "lifeArray": LIFE_YOUTH})
                    if i["servId"] not in national and i["servId"] not in skip]
        loc_list = [(i, c) for c in REGIONS
                    for i in list_items(getter, f"{LOCAL_BASE}/LcgvWelfarelist", {"ctpvNm": c, "lifeArray": LIFE_YOUTH})
                    if i["servId"] not in local and i["servId"] not in skip]
        todo = [("n", i) for i in nat_list] + [("l", i) for i, _ in loc_list]
        rep["pending"] = max(0, len(todo) - max_detail)
        for kind, item in todo[:max_detail]:
            sid = item["servId"]
            rep["detail_calls"] += 1
            try:
                if kind == "n":
                    d = _to_dict(getter(f"{NATIONAL_BASE}/NationalWelfaredetailedV001", {"callTp": "D", "servId": sid}))
                    d["servDtlLink"] = item.get("servDtlLink") or LINK.format(sid, "01")
                    national[sid] = d
                    rep["new_national"] += 1
                else:
                    d = _to_dict(getter(f"{LOCAL_BASE}/LcgvWelfaredetailed", {"servId": sid}))
                    item.setdefault("servDtlLink", LINK.format(sid, "02"))
                    local[sid] = {"list_item": item, "detail": d}
                    rep["new_local"] += 1
            except CollectAbort:
                raise
            except RuntimeError as e:
                rep["failed"].append((sid, str(e)[:60]))
    except CollectAbort as e:
        rep["aborted"] = str(e)
    save_store("local", local, refresh)
    save_store("national", national, refresh)
    return rep


def collect_gov24(fetcher=None, refresh: Path = REFRESH) -> dict:
    """fetch.fetch_youth_benefits 재사용(목록 조회만, 상세 없음). 새 항목만 저장."""
    if fetcher is None:
        from easytoon_app.fetch import fetch_youth_benefits as fetcher
    store = load_store("gov24", refresh)
    rows = asyncio.run(fetcher())
    new = [r for r in rows if r.id not in store]
    store.update({r.id: r.to_dict() for r in new})
    save_store("gov24", store, refresh)
    return {"new_gov24": len(new), "total": len(store)}
