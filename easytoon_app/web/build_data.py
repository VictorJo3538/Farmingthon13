"""bokjiro 원본 JSON + curation.json -> web/data.js, 이미지·아이콘·글꼴 복사 (표준 라이브러리만)."""
import json
import re
import shutil
from collections import Counter
from pathlib import Path

WEB = Path(__file__).resolve().parent
APP = WEB.parent
DATA = APP / "data"

# 큐레이션 항목이 없을 때만 쓰는 이름 기반 카테고리 단어표 (순서 = 우선순위)
CATEGORY_WORDS = [
    ("주거", ["월세", "전세", "주택"]),
    ("취업", ["면접", "취업", "인턴"]),
    ("창업", ["창업"]),
    ("금융", ["통장", "신용", "대출"]),
    ("교육", ["어학", "시험", "교육"]),
    ("건강", ["건강", "치료"]),
]

MARKS = re.compile(r"(?<!^)([❍■○◦])")


def guess_category(name):
    for cat, words in CATEGORY_WORDS:
        if any(w in name for w in words):
            return cat
    return "기타"


def breaks(text):
    return MARKS.sub(r"\n\1", text or "")


def as_list(v):
    if v is None:
        return []
    return v if isinstance(v, list) else [v]


def load(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


CAT_KO = {"housing": "주거", "employment": "취업", "startup": "창업", "finance": "금융",
          "education": "교육", "scholarship": "교육", "health": "건강", "welfare": "생활",
          "culture": "생활", "rights": "생활", "military": "생활"}
SIDO_FULL = {"서울": "서울특별시", "부산": "부산광역시", "대구": "대구광역시", "인천": "인천광역시",
             "광주": "광주광역시", "대전": "대전광역시", "울산": "울산광역시", "세종": "세종특별자치시",
             "경기": "경기도", "강원": "강원특별자치도", "충북": "충청북도", "충남": "충청남도",
             "전북": "전북특별자치도", "전남": "전라남도", "경북": "경상북도", "경남": "경상남도",
             "제주": "제주특별자치도"}


def _store(data_dir, name):
    try:
        return load(Path(data_dir) / "refresh" / f"raw_{name}.json")
    except (OSError, ValueError):
        return {}


def refresh_items(data_dir, skip_ids):
    """data/refresh/policies.json(전처리 결과) + raw_*.json(원본) -> 화면 형식. 기존 id는 건드리지 않는다."""
    try:
        policies = load(Path(data_dir) / "refresh" / "policies.json")
    except (OSError, ValueError):
        return []
    gov, loc, nat = (_store(data_dir, n) for n in ("gov24", "local", "national"))
    out = []
    for p in policies:
        try:
            pid = p["id"]
            if pid in skip_ids:
                continue
            region = p.get("super_region") or "전국"
            sido = "전국" if region == "전국" else SIDO_FULL.get(region, region)
            d = {}
            if pid in loc:
                d, link = loc[pid]["detail"], loc[pid]["list_item"].get("servDtlLink")
                summary, target, criteria = d.get("servDgst", ""), d.get("sprtTrgtCn"), d.get("slctCritCn")
                content, method = d.get("alwServCn"), d.get("aplyMtdCn")
                cycle, typ = d.get("sprtCycNm"), d.get("srvPvsnNm")
                sido = d.get("ctpvNm") or sido
            elif pid in nat:
                d = nat[pid]
                link, summary, target = d.get("servDtlLink"), d.get("wlfareInfoOutlCn", ""), d.get("tgtrDtlCn")
                criteria, content, method = d.get("slctCritCn"), d.get("alwServCn"), ""
                cycle, typ = d.get("sprtCycNm"), d.get("srvPvsnNm")
            elif pid in gov:
                g = gov[pid]
                link, summary, target = g.get("source_url"), g.get("summary", ""), g.get("target")
                criteria, content, method = g.get("criteria"), g.get("benefit"), g.get("apply_method")
                cycle, typ = None, g.get("support_type")
            else:
                continue
            income = p.get("income_threshold") if p.get("income_type") == "median_pct" else None
            out.append({
                "id": pid, "name": p["title"], "sido": sido, "sigungu": p.get("district") or None,
                "summary": summary or p.get("benefit_description") or "",
                "target": breaks(target), "criteria": breaks(criteria), "content": breaks(content),
                "applyMethod": breaks(method), "supportCycle": cycle, "supportType": typ,
                "officialUrl": link, "contacts": [], "attachments": [],
                "category": CAT_KO.get(p.get("category"), "기타"), "keywords": [],
                "ageMin": p.get("age_min"), "ageMax": p.get("age_max"), "incomeMax": income,
                "residency": "flexible" if sido == "전국" else "required",
                "applyStart": p.get("apply_start"), "applyEnd": p.get("apply_end"),
                "documents": [], "conditions": [], "webtoon": None,
            })
        except (KeyError, TypeError, AttributeError):
            continue
    return out


def load_optional(path, default):
    try:
        return load(path)
    except (OSError, ValueError):
        return default


def img_path(v):
    return f"img/{v}" if isinstance(v, str) and v else None


def attach_images(items, images):
    """images.json 하나만 그림의 출처다. 값은 img/<경로>, 없으면 None."""
    for it in items:
        im = images.get(it["id"]) or {}
        it["thumb"] = img_path(im.get("thumb"))
        it["cover"] = img_path(im.get("cover"))
        it["hero"] = img_path(im.get("hero"))
        it["promo"] = img_path(im.get("promo"))
        wt = img_path(im.get("webtoon"))
        it["webtoon"] = {"image": wt, "thumb": it["thumb"]} if wt else None
        it["webtoonTitle"] = im.get("webtoonTitle") or None
        it["heroTitle"] = im.get("heroTitle") or None
        it["promoTitle"] = im.get("promoTitle") or None


def build(data_dir=DATA, out_path=None):
    DATA_ = Path(data_dir)
    out_path = Path(out_path) if out_path else WEB / "data.js"
    curation = load(DATA_ / "curation.json")
    images = load_optional(DATA_ / "images.json", {})
    extras = load_optional(DATA_ / "extra_benefits.json", [])
    items = []
    for path in sorted(DATA_.glob("bokjiro/*/*.json")):
        raw = load(path)
        d = raw["detail"]
        l = raw["list_item"]
        cur = curation.get(d["servId"])

        contacts = [
            {"name": c.get("wlfareInfoReldNm", ""), "tel": c.get("wlfareInfoReldCn", "")}
            for c in as_list(d.get("inqplCtadrList"))
        ]
        attachments = [
            {"name": a.get("wlfareInfoReldNm", ""), "url": a.get("wlfareInfoReldCn", "")}
            for a in as_list(d.get("basfrmList"))
            if str(a.get("wlfareInfoReldCn", "")).startswith("http")
        ]

        item = {
            "id": d["servId"],
            "name": d["servNm"],
            "sido": d.get("ctpvNm"),
            "sigungu": d.get("sggNm") or None,
            "summary": d.get("servDgst", ""),
            "target": breaks(d.get("sprtTrgtCn")),
            "criteria": breaks(d.get("slctCritCn")),
            "content": breaks(d.get("alwServCn")),
            "applyMethod": breaks(d.get("aplyMtdCn")),
            "supportCycle": d.get("sprtCycNm"),
            "supportType": d.get("srvPvsnNm"),
            "officialUrl": l.get("servDtlLink"),
            "contacts": contacts,
            "attachments": attachments,
        }

        if cur:
            for k in ("category", "keywords", "ageMin", "ageMax", "incomeMax",
                      "residency", "applyStart", "applyEnd"):
                item[k] = cur.get(k)
            item["documents"] = cur.get("documents") or []
            item["conditions"] = cur.get("conditions") or []
        else:
            item.update(
                category=guess_category(d["servNm"]), keywords=[],
                ageMin=None, ageMax=None, incomeMax=None,
                residency="required", applyStart=None, applyEnd=None,
                documents=[], conditions=[],
            )
        items.append(item)

    items.extend(refresh_items(DATA_, {i["id"] for i in items}))
    seen = {i["id"] for i in items}
    for e in extras:
        if isinstance(e, dict) and e.get("id") and e["id"] not in seen:
            seen.add(e["id"])
            items.append(dict(e))
    attach_images(items, images)
    items.sort(key=lambda x: x["id"])
    # 임시 파일에 다 쓴 뒤 바꿔치기: 중간에 실패해도 기존 data.js는 그대로다.
    tmp = out_path.with_name(out_path.name + ".tmp")
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write("window.YI_DATA = ")
            json.dump(items, f, ensure_ascii=False, indent=1)
            f.write(";\n")
        tmp.replace(out_path)
    finally:
        tmp.unlink(missing_ok=True)
    return items


def copy_assets():
    img = WEB / "img"
    img.mkdir(exist_ok=True)
    images = load_optional(DATA / "images.json", {})
    used = set()
    for im in images.values():
        for k in ("thumb", "cover", "hero", "promo", "webtoon"):
            if isinstance(im.get(k), str) and im[k]:
                used.add(im[k])
    for rel in sorted(used):
        dst = img / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(APP / "pages" / "img" / rel, dst)
    # 아무 혜택도 안 쓰는 그림은 web/img/에서만 지운다 (pages/img/는 그대로)
    for f in sorted(img.rglob("*"), reverse=True):
        if f.is_file() and f.relative_to(img).as_posix() not in used:
            f.unlink()
        elif f.is_dir() and not any(f.iterdir()):
            f.rmdir()
    shutil.copytree(APP / "pages" / "icons", WEB / "icons", dirs_exist_ok=True)
    fonts = WEB / "fonts"
    fonts.mkdir(exist_ok=True)
    for ttf in (APP / "fonts").glob("*.ttf"):
        shutil.copy2(ttf, fonts / ttf.name)


if __name__ == "__main__":
    items = build()
    copy_assets()
    print(f"총 {len(items)}건")
    for cat, n in Counter(i["category"] for i in items).most_common():
        print(f"{cat} {n}")
