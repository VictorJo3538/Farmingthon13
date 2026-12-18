"""라이브 연동 테스트: 정해 둔 gov24 서비스 5건을 그때그때 받아 화면 스키마로 바꾼다. 저장 파일 없음."""
import hashlib
import json
import os
import urllib.parse
import urllib.request

BASE = "https://api.odcloud.kr/api/gov24/v3/"
# id: (분류, 시도, 나이 하한, 나이 상한, 검색어)
ITEMS = {
    "161300000088": ("금융", "전국", 19, 34, ["청약", "통장"]),
    "149200005023": ("교육", "전국", 15, 34, ["자격증", "응시료"]),
    "174100000087": ("취업", "전국", 15, 34, ["상담", "청년카페"]),
    "611000019617": ("건강", "서울특별시", 19, 39, ["심리상담", "마음건강"]),
    "611000000170": ("주거", "서울특별시", 19, 39, ["이사비", "중개보수"]),
}


def fetch_one(sid, key):
    q = urllib.parse.urlencode({"page": 1, "perPage": 1, "cond[서비스ID::EQ]": sid, "serviceKey": key})
    with urllib.request.urlopen(BASE + "serviceDetail?" + q, timeout=15) as r:
        data = json.load(r).get("data") or []
    if not data or data[0].get("서비스ID") != sid:
        raise ValueError("응답에 서비스가 없음")
    return data[0]


def to_item(d):
    sid = d["서비스ID"]
    cat, sido, lo, hi, kw = ITEMS[sid]
    t = lambda k: (d.get(k) or "").replace("\r\n", "\n").strip()
    url = t("온라인신청사이트URL")
    return {
        "id": "LIVE_" + sid, "source": "live", "name": t("서비스명"), "sido": sido, "sigungu": None,
        "summary": t("서비스목적"), "target": t("지원대상"), "criteria": t("선정기준"), "content": t("지원내용"),
        "applyMethod": t("신청방법"), "supportCycle": t("신청기한") or None, "supportType": t("지원유형") or None,
        "officialUrl": url if url.startswith("http") else None, "contacts": [], "attachments": [],
        "category": cat, "keywords": kw, "ageMin": lo, "ageMax": hi, "incomeMax": None,
        "residency": "flexible" if sido == "전국" else "required", "applyStart": None, "applyEnd": None,
        "documents": [], "conditions": [], "thumb": None, "cover": None, "hero": None, "promo": None,
        "webtoon": None, "webtoonTitle": None, "heroTitle": None, "promoTitle": None,
    }


def fetch_raws(fetch=None):
    """({서비스ID: 원문}, 실패한 ID). 오류 문구에는 키가 섞일 수 있어 ID만 돌려준다."""
    key = os.environ.get("DATA_GO_KR_KEY", "")
    if not key:
        raise RuntimeError("DATA_GO_KR_KEY가 없습니다")
    fetch = fetch or fetch_one
    raws, failed = {}, []
    for sid in ITEMS:
        try:
            raws[sid] = fetch(sid, key)
        except Exception:
            failed.append(sid)
    return raws, failed


def pre_raw(d):
    """serviceDetail 원문 -> 전처리(pipeline/preprocess) 입력 raw."""
    sid = d["서비스ID"]
    t = lambda k: (d.get(k) or "").strip()
    return {"id": sid, "name": t("서비스명"), "host_org": t("소관기관명"), "summary": t("서비스목적"),
            "target": t("지원대상"), "criteria": t("선정기준"), "benefit": t("지원내용"),
            "support_type": t("지원유형"), "apply_method": t("신청방법"), "apply_deadline": t("신청기한"),
            "super_region": "전국" if ITEMS[sid][1] == "전국" else "서울"}


def source_hash(raw):
    return hashlib.sha256(json.dumps(raw, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def merge(item, rec):
    """전처리 결과로 to_item() 값을 덮어쓴다. 값이 없으면 기존 값 유지."""
    for dst, src in (("ageMin", "age_min"), ("ageMax", "age_max"), ("applyStart", "apply_start"),
                     ("applyEnd", "apply_end"), ("summary", "benefit_description")):
        if rec.get(src) not in (None, ""):
            item[dst] = rec[src]
    return item


def refresh(db, caller, fetch=None, log=print, now=None):
    """수집 -> (바뀐 것만) 전처리 -> DB 저장. 반환 (failed, 호출 횟수). caller는 make_caller() 결과."""
    import datetime
    import tempfile
    from pathlib import Path
    from easytoon_app.pipeline import preprocess as pp
    from easytoon_app import credits as cr

    stamp = (now or datetime.datetime.now()).strftime("%Y-%m-%d %H:%M:%S")
    details, failed = fetch_raws(fetch)
    log(f"[수집] {len(details)}/{len(ITEMS)}건")
    todo, pres = [], {}
    for sid, d in details.items():
        pre = pre_raw(d)
        pres[sid] = (pre, source_hash(pre))
        old = db.get("LIVE_" + sid)
        if not (old and old["source_hash"] and old["source_hash"] == pres[sid][1]):
            todo.append(sid)
    recs, calls = {}, 0
    before = cr.get_credits() if todo else None
    if todo:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "policies.json"
            rep = pp.run([("gov24", pres[s][0]) for s in todo], caller, limit=len(ITEMS), out_path=out)
            calls = rep["calls"]
            try:
                recs = {r["id"]: r for r in json.loads(out.read_text(encoding="utf-8"))}
            except (OSError, ValueError):
                recs = {}
    usage = getattr(caller, "usage", None) or {}
    log(f"[LLM] 호출 {calls}회 · 입력 {usage.get('in', 0):,} / 출력 {usage.get('out', 0):,} 토큰")
    saved = 0
    for sid, d in details.items():
        pre, h = pres[sid]
        if sid in todo:
            item = to_item(d)
            rec = recs.get(sid)
            if rec:
                merge(item, rec)
            db.upsert("LIVE_" + sid, h if rec else "", d, item, stamp)  # 실패면 해시를 비워 다음에 재시도
        else:
            old = db.get("LIVE_" + sid)
            db.upsert("LIVE_" + sid, old["source_hash"], d, old["item"], stamp)
        saved += 1
    log(f"[DB] {saved}건 저장")
    after = cr.get_credits()
    if after:
        used = f"{before[0] - after[0]:,.2f}" if before else ("0.00" if not todo else "-")
        log(f"[크레딧] 이번 사용 {used} · 남음 {after[0]:,.2f} / {after[1]:,.2f}")
    else:
        log("[크레딧] 조회 실패")
    return failed, calls


def read(db):
    """DB에서 화면 응답을 만든다(외부 호출 없음)."""
    rows = db.all_items()
    at = max((r["fetched_at"] for r in rows), default=None)
    return {"items": [r["item"] for r in rows], "fetchedAt": at[11:] if at else None}
