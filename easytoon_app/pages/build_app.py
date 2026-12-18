"""
pages/01~08.html(피그마 정적 화면)을 눌러서 이동하는 앱 하나(pages/app.html)로 묶는다.

    python easytoon_app/pages/build_app.py        # 어디서 실행해도 된다

- 01~08.html과 pages_backup/은 읽기만 한다(수정하지 않는다).
- app.html은 서버 없이 더블클릭으로 열린다(fetch 없음, 바닐라 JS, #/경로 이동). 이미지는 img/를 그대로 쓴다.
- 화면 = 각 파일의 'min-height: 844px' 최상위 div. 태그 중간에서 잘린 화면은 쓰지 않는다.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

# (화면 id, 파일, 그 파일 안에서 몇 번째 화면인지)
SCREENS = [
    ("home", "01.html", 0),              # 홈 첫 화면
    ("match", "02.html", 0),             # 맞춤 혜택: 조건 입력
    ("result", "02.html", 3),            # 조건 확인 결과(서울)
    ("roadmap", "03.html", 0),           # 수혜 로드맵
    ("detail-0", "04.html", 0), ("detail-1", "04.html", 1), ("detail-2", "04.html", 2),
    ("detail-3", "04.html", 3), ("detail-4", "04.html", 4),
    ("webtoon", "05.html", 0),
    ("docs-rent-0", "06.html", 0), ("docs-rent-1", "06.html", 1),   # 월세: 서류 자동 준비 진행
    ("docs-rent-2", "06.html", 2), ("docs-rent-3", "06.html", 3),
    ("docs-ks-start", "06.html", 7), ("docs-ks-50", "06.html", 4),  # 국가장학금: 시작 → 50% → 100% → 완료
    ("docs-ks-100", "06.html", 5), ("docs-ks-done", "06.html", 6),
    ("vault-empty", "07.html", 0), ("vault-tpl", "07.html", 1),     # 보관함: 비었을 때 / 1개 있을 때(복제용 틀)
    ("my", "08.html", 0), ("profile-edit", "08.html", 1), ("recent", "08.html", 5),
    # extra/: 잘린 화면 보완 + 피그마에만 있는 화면 (tools/make_extra.py가 만든다)
    ("explore", "extra/explore.html", 0), ("explore-info", "extra/explore_info.html", 0),
    ("search-jachwi", "extra/search_jachwi.html", 0), ("result-gg", "extra/result_gg.html", 0),
    ("roadmap-expanded", "extra/roadmap_expanded.html", 0),
    ("combo-living", "extra/combo_living.html", 0), ("combo-compare", "extra/combo_compare.html", 0),
    ("combo-swapped", "extra/combo_swapped.html", 0), ("combo-housing", "extra/combo_housing.html", 0),
    ("combo-job", "extra/combo_job.html", 0),
    ("webtoon-oven", "extra/webtoon_oven.html", 0), ("webtoon-bus", "extra/webtoon_bus.html", 0),
    ("webtoon-room", "extra/webtoon_room.html", 0), ("webtoon-receipt", "extra/webtoon_receipt.html", 0),
    ("webtoon-orange", "extra/webtoon_orange.html", 0), ("webtoon-exam", "extra/webtoon_exam.html", 0),
    ("webtoon-med", "extra/webtoon_med.html", 0), ("vault-schedule", "extra/vault_schedule.html", 0),
]
# 웹툰 보기 버튼이 05로 가는 혜택. 나머지 혜택은 "웹툰 준비 중". (05는 학자금대출 웹툰이라 학자금과 가장 가까운 혜택으로 정함)
WEBTOON_BENEFITS = ["2027년 1학기 국가장학금"]
# 카드 제목 중 웹툰 에피소드 카드. 05로 가는 것은 "다시, 첫 문장부터"뿐.
WEBTOON_TITLES = ["다시, 첫 문장부터", "이번 달도 약값을 빼면", "버스표 세 장", "한 칸에 다 적었는데",
                  "첫 면접, 뭐 입지?", "주황색 파일 못 봤어?", "시험 두 번 봤을 뿐인데", "책갈피가 된 영수증",
                  "오븐은 딱 맞는데?"]
# 웹툰 카드 → 열리는 화면(경로). "detail:"은 혜택 핵심 정보 화면.
WEBTOON_ROUTE = {"다시, 첫 문장부터": "webtoon", "오븐은 딱 맞는데?": "webtoon/oven", "버스표 세 장": "webtoon/bus",
                 "한 칸에 다 적었는데": "webtoon/room", "책갈피가 된 영수증": "webtoon/receipt",
                 "주황색 파일 못 봤어?": "webtoon/orange", "시험 두 번 봤을 뿐인데": "webtoon/exam",
                 "이번 달도 약값을 빼면": "webtoon/med", "첫 면접, 뭐 입지?": "detail:서울 취업날개"}
# "다른 웹툰도 볼까요?" 순환 순서(피그마 05 프레임 순서)와 분류
CYCLE = ["다시, 첫 문장부터", "오븐은 딱 맞는데?", "버스표 세 장", "한 칸에 다 적었는데",
         "책갈피가 된 영수증", "주황색 파일 못 봤어?", "시험 두 번 봤을 뿐인데", "이번 달도 약값을 빼면"]
WEB_CAT = {"다시, 첫 문장부터": "금융 지원", "오븐은 딱 맞는데?": "창업 지원", "버스표 세 장": "취업 지원",
           "한 칸에 다 적었는데": "주거 지원", "책갈피가 된 영수증": "취업 지원", "주황색 파일 못 봤어?": "주거 지원",
           "시험 두 번 봤을 뿐인데": "취업 지원", "이번 달도 약값을 빼면": "건강 지원"}
# 이미지: 혜택 제목 → 썸네일, 웹툰 제목 → 썸네일, 04 상세 제목 → 큰 이미지 (pages/img/figma/)
BEN_IMG = {"서울시 청년월세지원": "b_rent", "천원의 아침밥": "b_meal", "2027년 1학기 국가장학금": "b_ks",
           "서울 기후동행패스": "b_climate", "서울 취업날개": "b_wing", "서울 청년수당": "b_allow",
           "국민내일배움카드": "b_naeil"}
WEB_IMG = {"다시, 첫 문장부터": "w_restart", "이번 달도 약값을 빼면": "w_med", "오븐은 딱 맞는데?": "w_oven",
           "버스표 세 장": "w_bus", "한 칸에 다 적었는데": "w_room", "첫 면접, 뭐 입지?": "w_suit",
           "주황색 파일 못 봤어?": "w_orange", "시험 두 번 봤을 뿐인데": "w_exam", "책갈피가 된 영수증": "w_receipt"}
DET_IMG = {"서울시 청년월세지원": "d_rent", "천원의 아침밥": "d_meal", "2027년 1학기 국가장학금": "d_ks",
           "서울 기후동행패스": "d_climate", "서울 취업날개": "d_wing"}
# 웹툰 제목 치환: (기존 제목, 새 제목, 기존 분류, 새 분류, 오븐 치환 여부)
TITLE_SWAPS = [("교통비 아끼는 법", "한 칸에 다 적었는데", "교통 지원", "주거 지원", False),
               ("취준에도 월급이 있다면", "주황색 파일 못 봤어?", "취업 지원", "주거 지원", False),
               ("내가 디자이너가 된다면", "시험 두 번 봤을 뿐인데", "교육 지원", "취업 지원", False),
               ("오븐은 딱 맞는데?", "이번 달도 약값을 빼면", "창업 지원", "건강 지원", True)]
EXTRA_TITLES = ["국민내일배움카드"]   # 상세 화면은 없지만 카드로 나오는 혜택

TAG = re.compile(r"<(/?)div\b[^>]*>", re.I)
META = re.compile(r"^\S+\s+·\s+\S")


def blocks(s: str):
    """(시작, 끝|None) — 끝이 None이면 div가 닫히지 않은(잘린) 화면."""
    out = []
    for m in re.finditer(r'<div\b[^>]*min-height: 844px[^>]*>', s):
        depth, end = 0, None
        for t in TAG.finditer(s, m.start()):
            depth += -1 if t.group(1) else 1
            if depth == 0:
                end = t.end()
                break
        out.append((m.start(), end))
    return out


def texts(chunk: str):
    return [t.strip() for t in re.findall(r">([^<>]+)<", chunk) if t.strip()]


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


ICON_DIR = HERE / "icons"
NAV_ORDER = ["home", "search", "match", "saved", "profile"]          # 탭 순서
NAV_BY_SIZE = {("18", "18"): 0, ("19", "19"): 1, ("18", "15"): 2, ("14", "18"): 3, ("16", "18"): 4}
NAV_ON = {"home": "1", "search": "2", "match": "3", "saved": "4", "profile": "profile"}   # 선택된 탭 = nav/1~4
EMPTY_OUTLINE = re.compile(r'<div style="([^"]*\boutline: [^"]*)"></div>')
STROKE = re.compile(r'stroke="#\w+"')


def read_svg(rel: str):
    t = (ICON_DIR / rel).read_text(encoding="utf-8")
    m = re.search(r"<svg ([^>]*)>(.*)</svg>", t, re.S)
    attrs = re.sub(r'\s*xmlns="[^"]*"', "", m.group(1))
    return attrs, m.group(2).strip()


def nav_inner(name: str, selected: bool) -> str:
    inner = read_svg(f"nav/{NAV_ON[name] if selected else name}.svg")[1]
    if selected and name == "profile":
        return inner                                  # profile.svg는 파랑뿐
    if name == "profile":                             # 비선택 MY: stroke만 #B5B5BD
        return STROKE.sub('stroke="#B5B5BD"', inner)
    return inner


def svg_tag(attrs: str, inner: str, ic: str, extra: str = "") -> str:
    return f'<svg {attrs} data-ic="{ic}" style="position:absolute;left:0;top:0;display:block{extra}">{inner}</svg>'


def swap_icons(chunk: str, stats: dict) -> str:
    """피그마가 윤곽선(네모)으로만 남긴 아이콘 div를 같은 자리에 인라인 SVG로 바꾼다."""
    def rep(m):
        st = m.group(1)
        if "border-radius" in st:
            return m.group(0)
        w = re.search(r"width: ([\d.]+)px", st); h = re.search(r"height: ([\d.]+)px", st)
        c = re.search(r"outline: [\d.]+px (var\([^)]*\)|\w+) solid", st)
        if not (w and h and c):
            return m.group(0)
        w, h, col = w.group(1), h.group(1), c.group(1)
        hexc = re.search(r"#\w+", col)
        blue = bool(hexc) and hexc.group(0).upper() == "#0EA4CD"
        if "left:" in st and (w, h) in NAV_BY_SIZE and col != "white" and "position: absolute" in st:   # 하단 탭
            name = NAV_ORDER[NAV_BY_SIZE[(w, h)]]
            attrs, _ = read_svg(f"nav/{name}.svg")
            stats["nav"] += 1
            return svg_tag(attrs, nav_inner(name, blue), "nav-" + name, "") .replace("<svg ", f'<svg data-sel="{1 if blue else 0}" ', 1)
        if (w, h) == ("17.42", "17.42"):                   # 검색창 돋보기(22×22 칸)
            attrs, inner = read_svg("nav/search.svg"); stats["search"] = stats.get("search", 0) + 1
            return svg_tag(attrs.replace('width="24" height="24"', 'width="22" height="22"'), inner, "search")
        if (w, h) == ("9.33", "10.67"):                    # ▷ 웹툰 보기
            attrs, inner = read_svg("ui/play.svg"); stats["play"] += 1
            return svg_tag(attrs, STROKE.sub(f'stroke="{col}"', inner), "play")
        if (w, h) == ("9.33", "12"):                       # 저장
            attrs, inner = read_svg("ui/saved.svg"); stats["saved"] += 1
            return svg_tag(attrs, STROKE.sub(f'stroke="{col}"', inner), "bookmark")
        if (w, h) == ("10", "5") and "left:" not in st:    # 선택 상자 ˅ (스타일에 --up: 1이 있으면 ˄)
            attrs, inner = read_svg("ui/Chevron.svg"); stats["chevron"] += 1
            if "--up: 1" in st:
                return svg_tag(attrs, read_svg("ui/5.svg")[1], "chevron", ";position:static").replace("<svg ", '<svg data-up="1" ', 1)
            return svg_tag(attrs, inner, "chevron", ";position:static")
        return m.group(0)
    return EMPTY_OUTLINE.sub(rep, chunk)


def left_over(chunk: str) -> int:
    return sum(1 for m in EMPTY_OUTLINE.finditer(chunk) if "border-radius" not in m.group(1))


# ---------------------------------------------------------------- 피그마 맞추기(작업지시서 3-1~3-4)
FONT_OLD = "font-family: Noto Sans KR;"
FONT_NEW = "font-family: Pretendard, 'Noto Sans KR', sans-serif;"   # style="..." 안이라 작은따옴표


def fix_fonts(chunk: str) -> str:
    return chunk.replace(FONT_OLD, FONT_NEW)


def fix_watch_button(chunk: str) -> tuple:
    """고정 패딩(28/47) 때문에 두 줄로 넘어가는 '웹툰 보기' 버튼을 고친다."""
    n = 0
    def rep(m):
        nonlocal n
        n += 1
        st = m.group(1).replace("padding-left: 28px; padding-right: 47px", "padding-left: 10px; padding-right: 10px")
        return '<div style="' + st.replace("justify-content: flex-start", "justify-content: center") + '">'
    out = re.sub(r'<div style="([^"]*padding-left: 28px; padding-right: 47px[^"]*)">', rep, chunk)
    out = re.sub(r'(<div style="[^"]*)(">웹툰 보기</div>)', r'\1; white-space: nowrap\2', out)
    return out, n


def swap_webtoon_titles(chunk: str, oven: bool) -> str:
    """제목을 바꾼 뒤 바로 뒤에 처음 나오는 분류 글 하나만 바꾼다(짝 단위)."""
    for old, new, ocat, ncat, is_oven in TITLE_SWAPS:
        if is_oven and not oven:
            continue
        pos = 0
        while True:
            i = chunk.find(">" + old + "<", pos)
            if i < 0:
                break
            chunk = chunk[:i] + ">" + new + "<" + chunk[i + len(old) + 2:]
            j = chunk.find(">" + ocat + "<", i)
            nxt = chunk.find(">" + old + "<", i)
            if j >= 0 and (nxt < 0 or j < nxt):
                chunk = chunk[:j] + ">" + ncat + "<" + chunk[j + len(ocat) + 2:]
            pos = i + len(new)
    return chunk


IMG_TAG = re.compile(r'<img\b[^>]*?\bsrc="([^"]*)"[^>]*>')


def swap_images(chunk: str, where: str) -> str:
    out, last = [], 0
    for m in IMG_TAG.finditer(chunk):
        src = m.group(1)
        kind = None
        if src == "img/credit.webp":
            continue
        if "placehold.co/72x92" in src or src.endswith("img/rent_thumb.webp"):
            kind = BEN_IMG
        elif "placehold.co/113x149" in src or (src.endswith("_thumb.webp") and src.startswith("img/")):
            kind = WEB_IMG
        elif "placehold.co/358x205" in src:
            kind = {"등록금 어떡하지?": "hero_home"}
        elif "placehold.co/328x185" in src or src.endswith("img/rent_wide.webp"):
            kind = DET_IMG
        if kind is None:
            continue
        nxt = chunk.find("<img", m.end())
        text = re.sub(r"<[^>]*>", "\n", chunk[m.end(): nxt if nxt >= 0 else len(chunk)])
        pos = {t: text.find(t) for t in kind if text.find(t) >= 0}
        if not pos:
            raise SystemExit(f"[{where}] 이미지의 제목을 찾지 못했습니다: src={src} 위치={m.start()}")
        f = kind[min(pos, key=pos.get)]
        tag = m.group(0).replace(src, f"img/figma/{f}.webp")
        if "object-fit" not in tag:
            tag = re.sub(r'style="([^"]*)"', lambda x: f'style="{x.group(1)}; object-fit: cover"', tag, count=1)
        out.append(chunk[last:m.start()]); out.append(tag); last = m.end()
    out.append(chunk[last:])
    return "".join(out)


def other_card(card_tpl: str, title: str) -> str:
    """'다른 웹툰도 볼까요?' 카드 한 칸: 틀의 제목·분류·그림만 바꾼다(그림은 swap_images가 제목으로 정한다)."""
    c = re.sub(r">[^<>]+<(/div>\s*</div>\s*<div style=\"color: var\(--color-text-muted)", ">" + title + r"<\1", card_tpl, count=1)
    c = re.sub(r"(font-weight: 500; line-height: 15px; word-wrap: break-word\">)[^<>]+(</div>)", r"\g<1>" + WEB_CAT[title] + r"\g<2>", c, count=1)
    return re.sub(r'src="[^"]*"', 'src="https://placehold.co/113x149"', c, count=1)


def set_others(chunk: str, titles: list) -> str:
    """'다른 웹툰도 볼까요?' 아래 3칸을 titles 3편으로 바꾼다."""
    lines = chunk.split("\n")
    h = next(i for i, l in enumerate(lines) if ">다른 웹툰도 볼까요?<" in l)
    row = h + 1                                        # height: 206px 가로 줄
    ind = len(lines[row]) - len(lines[row].lstrip())
    end = next(i for i in range(row + 1, len(lines)) if lines[i] == " " * ind + "</div>")
    c0 = row + 1                                       # 첫 카드
    cind = len(lines[c0]) - len(lines[c0].lstrip())
    cend = next(i for i in range(c0 + 1, len(lines)) if lines[i] == " " * cind + "</div>")
    tpl = "\n".join(lines[c0:cend + 1])
    cards = [other_card(tpl, t) for t in titles]
    return "\n".join(lines[:row + 1] + cards + lines[end:])


def drop_demo_notes(html: str) -> str:
    """화면의 시연·가상 안내 문구를 지운다(원본 01~08.html과 extra/는 그대로)."""
    for t in ("시연용으로 실제 서류는 발급되지 않아요.",
              "실제 서류는 발급되지 않았어요.<br/>신청 전 원본과 발급일을 확인해 주세요.",
              "시연용 혜택과 금액이에요.<br/>실제 신청이나 수혜에는 영향이 없어요."):
        # 안내 첫 줄만 지우고, "원본과 발급일 확인" 안내는 남긴다
        keep = "신청 전 원본과 발급일을 확인해 주세요." if "원본" in t else ""
        if keep:
            html = html.replace(t, keep)
        else:
            html = re.sub(r"<div\b[^<>]*>\s*" + re.escape(t) + r"\s*</div>", "", html)
    for old, new in ((" · 시연용 예시", ""), (" · 시연용", ""), (" · 가상 이야기", ""),
                     ("모의 발급", "발급"), ("시연용 조합이에요", "준비 중이에요")):
        html = html.replace(old, new)
    return html


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    files = {f: (HERE / f).read_text(encoding="utf-8", newline="") for f in sorted({f for _, f, _ in SCREENS})}
    allblocks = {f: blocks(s) for f, s in files.items()}
    for f in sorted(HERE.glob("0*.html")):                      # 쓰지 않는 파일도 현황 집계용으로 읽는다
        files.setdefault(f.name, f.read_text(encoding="utf-8", newline=""))
        allblocks.setdefault(f.name, blocks(files[f.name]))

    sections, used = [], set()
    stats = {"nav": 0, "play": 0, "saved": 0, "chevron": 0, "watchbtn": 0}
    left = 0
    for sid, f, i in SCREENS:
        a, e = allblocks[f][i]
        if e is None:
            raise SystemExit(f"{f}[{i}]는 잘린 화면입니다. SCREENS에서 빼 주세요.")
        used.add((f, i))
        body = files[f][a:e].replace("\r", "")
        if sid == "webtoon":                            # 05 본문 그림은 유지, 아래 3칸만 순환 규칙으로
            k = CYCLE.index("다시, 첫 문장부터")
            body = set_others(body, [CYCLE[(k + d) % len(CYCLE)] for d in (1, 2, 3)])
        body = swap_icons(body, stats)
        body = fix_fonts(body)
        if sid == "home":                               # 홈 글자 잘림: 고정 폭 → 늘어나는 폭 + 단어 단위 줄바꿈
            body = body.replace("width: 167px;", "align-self: stretch; word-break: keep-all;").replace("width: 209px;", "align-self: stretch; word-break: keep-all;")
        body, nbtn = fix_watch_button(body); stats["watchbtn"] += nbtn
        if not (sid == "webtoon" or sid.startswith("webtoon-")):
            body = swap_webtoon_titles(body, oven=(f in ("01.html", "08.html") or sid.startswith("explore") or sid == "search-jachwi"))
        body = swap_images(body, sid)
        left += left_over(body)
        sections.append(f'<section class="screen" id="s-{sid}">{body}</section>')

    # 04 상세 화면 → 혜택 제목 목록
    details = []
    for sid, f, i in SCREENS:
        if sid.startswith("detail-"):
            a, e = allblocks[f][i]
            ts = texts(files[f][a:e])
            details.append(ts[ts.index("지원 내용") - 1])
    titles = details + [t for t in EXTRA_TITLES if t not in details]

    # 혜택별 카드 정보(분야·마감 / 한 줄 요약): 모든 완결 화면에서 "분야 · 상태 → 제목 → 요약" 패턴을 모은다
    info = {}
    for f, bs in allblocks.items():
        for a, e in bs:
            if e is None:
                continue
            ts = texts(files[f][a:e])
            for k, t in enumerate(ts):
                if t in titles and 0 < k < len(ts) - 1 and META.match(ts[k - 1]):
                    rec = info.setdefault(t, {})
                    rec.setdefault("meta", ts[k - 1])
                    nxt = ts[k + 1]
                    if "summary" not in rec and len(nxt) < 60 and not META.match(nxt) and nxt not in ("웹툰 보기", "저장", "핵심 정보"):
                        rec["summary"] = nxt

    data = {"details": details, "titles": titles, "webtoons": WEBTOON_TITLES,
            "webtoonBenefits": WEBTOON_BENEFITS, "webtoonRoute": WEBTOON_ROUTE, "info": info,
            "thumbs": {t: f"img/figma/{f}.webp" for t, f in BEN_IMG.items()},
            "navOrder": NAV_ORDER,
            "nav": {n: [nav_inner(n, False), nav_inner(n, True)] for n in NAV_ORDER},
            "chevUp": read_svg("ui/5.svg")[1], "chevDown": read_svg("ui/Chevron.svg")[1]}
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    html = (TEMPLATE.replace("__SECTIONS__", "\n".join(sections)).replace("__DATA__", payload))
    html = drop_demo_notes(html)
    out = HERE / "app.html"
    out.write_text(html, encoding="utf-8", newline="\n")

    print(f"app.html 생성: {out.stat().st_size // 1024}KB, 화면 {len(sections)}개 사용")
    for f in sorted(allblocks):
        bs = allblocks[f]
        cut = [i for i, (_, e) in enumerate(bs) if e is None]
        skipped = [i for i, (_, e) in enumerate(bs) if e is not None and (f, i) not in used]
        print(f"  {f}: 전체 {len(bs)} / 사용 {sum((f, i) in used for i in range(len(bs)))} / "
              f"잘림 제외 {cut} / 중복·상태 변형 미사용 {skipped}")
    print("아이콘 교체:", stats, "/ 남은 윤곽선 도형:", left)
    for pat in ("placehold.co", "font-family: Noto Sans KR;", "교통비 아끼는 법", "취준에도 월급이 있다면", "내가 디자이너가 된다면"):
        print(f"  검사 '{pat}':", html.count(pat))
    print("혜택 정보:", {t: (v.get("meta"), v.get("summary")) for t, v in info.items()})


TEMPLATE = r"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>청년이지툰</title>
<style>
  @font-face { font-family: "Black Han Sans"; src: url("../fonts/BlackHanSans-Regular.ttf") format("truetype"); font-display: block; }
  @font-face { font-family: "Pretendard"; src: url("../fonts/PretendardVariable.ttf") format("truetype"); font-weight: 45 920; font-display: block; }
  *, *::before, *::after { box-sizing: border-box; }
  html, body { margin: 0; background: #0b0b0d; }
  #app { width: 390px; max-width: 100%; margin: 0 auto; background: #0b0b0d; position: relative; }
  .screen { display: none; }
  .screen.on { display: block; }
  /* 하단 탭바: 화면 아래에 떠 있고 본문이 그 밑으로 스크롤된다 */
  .screen > div { min-height: max(844px, 100vh) !important; min-height: max(844px, 100dvh) !important; }
  .screen div[style*="height: 75px"][style*="background-input"] {
    position: sticky; bottom: calc(12px + env(safe-area-inset-bottom, 0px)); z-index: 5;
    margin: auto 12px calc(12px + env(safe-area-inset-bottom, 0px)); border-radius: 24px; overflow: hidden;
    box-shadow: 0 8px 24px rgba(0,0,0,.55), inset 0 0 0 1px rgba(255,255,255,.08); }
  .dd { position: relative; }
  .dd select { position: absolute; inset: 0; width: 100%; height: 100%; opacity: 0; cursor: pointer; font-size: 16px; }
  .dd:focus-within { outline: 1px solid #07A0CC !important; }
  .age { width: 100%; min-width: 0; border: 0; padding: 0; outline: 0; background: transparent; color: #FAFAFC; font: inherit; }
  .panel { display: none; align-self: stretch; flex-direction: column; gap: 8px; }
  .panel.open { display: flex; }
  .panel label { display: flex; justify-content: space-between; align-items: center; gap: 12px;
                 font: 500 13px "Pretendard", sans-serif; color: #BCBCC6; }
  .panel select { flex: 0 0 60%; padding: 10px; border: 1px solid #3A3A40; border-radius: 10px;
                  background: #19191C; color: #FAFAFC; font: inherit; }
  #toast { position: fixed; left: 50%; bottom: 96px; transform: translate(-50%, 12px); max-width: 80vw;
           padding: 10px 16px; border-radius: 20px; background: rgba(250,250,252,.96); color: #151515;
           font: 500 13px/1.4 "Pretendard", "Malgun Gothic", sans-serif; opacity: 0; pointer-events: none;
           transition: opacity .18s, transform .18s; z-index: 10; text-align: center; }
  #toast.on { opacity: 1; transform: translate(-50%, 0); }
</style>
</head>
<body>
<div id="app">
__SECTIONS__
</div>
<div id="toast" role="status" aria-live="polite"></div>

<script>
(function () {
  "use strict";
  var D = __DATA__;
  var RENT = "서울시 청년월세지원", KS = "2027년 1학기 국가장학금";
  var TABS = ["홈", "탐색", "맞춤 혜택", "보관함", "MY"];
  var STATIC = ["home", "match", "result", "roadmap", "webtoon", "my", "profile-edit", "recent", "vault",
                "docs/rent/0", "docs/rent/1", "docs/rent/2", "docs/rent/3",
                "docs/ks/start", "docs/ks/50", "docs/ks/100", "docs/ks/done",
                "explore", "explore-info", "search-jachwi", "result-gg", "roadmap-expanded",
                "combo/living", "combo/compare", "combo/swapped", "combo/housing", "combo/job",
                "webtoon/oven", "webtoon/bus", "webtoon/room", "webtoon/receipt", "webtoon/orange",
                "webtoon/exam", "webtoon/med", "vault-schedule"];
  var SAVE_KEY = "yi_saved_v1";

  function $(s) { return document.querySelector(s); }
  function norm(s) { return (s || "").replace(/\s+/g, " ").trim(); }
  function sid(key) { return "s-" + key.replace(/\//g, "-"); }

  /* ---------- 저장(보관함) ---------- */
  var mem = [];
  function loadSaved() { try { return JSON.parse(localStorage.getItem(SAVE_KEY) || "[]"); } catch (e) { return mem.slice(); } }
  function storeSaved(a) { mem = a.slice(); try { localStorage.setItem(SAVE_KEY, JSON.stringify(a)); } catch (e) {} }

  /* ---------- 토스트 ---------- */
  var toastTimer;
  function toast(msg) {
    var t = $("#toast"); t.textContent = msg; t.classList.add("on");
    clearTimeout(toastTimer); toastTimer = setTimeout(function () { t.classList.remove("on"); }, 1700);
  }
  var SOON = "준비 중이에요";

  /* ---------- 아이콘 상태(하단 탭 선택 / 저장 채움 / 접힘 화살표) ---------- */
  var TABSEL = { "home": 0, "match": 2, "result": 2, "roadmap": 2, "vault": 3, "my": 4, "profile-edit": 4, "recent": 4,
                 "explore": 1, "explore-info": 1, "search-jachwi": 1,
                 "result-gg": 2, "roadmap-expanded": 2, "combo/living": 2, "combo/compare": 2, "combo/swapped": 2,
                 "combo/housing": 2, "combo/job": 2, "vault-schedule": 3,
                 "webtoon/oven": 0, "webtoon/bus": 0, "webtoon/room": 0, "webtoon/receipt": 0, "webtoon/orange": 0,
                 "webtoon/exam": 0, "webtoon/med": 0 };
  var SEL_ON = "var(--color-brand-primary, #0EA4CD)", SEL_OFF = "var(--color-text-muted, #B4B4BE)";
  function setTab(section, idx) {
    section.querySelectorAll('[style*="height: 75px"]').forEach(function (bar) {
      var items = bar.children, orig = bar.querySelector("svg[data-sel]");
      var sel = idx;
      if (sel === undefined || sel === null) {
        sel = -1;
        for (var i = 0; i < items.length; i++) { var o = items[i].querySelector("svg[data-sel]"); if (o && o.getAttribute("data-sel") === "1") sel = i; }
      }
      for (var j = 0; j < items.length; j++) {
        var svg = items[j].querySelector("svg"), lab = items[j].lastElementChild;
        if (svg && D.nav[D.navOrder[j]]) svg.innerHTML = D.nav[D.navOrder[j]][j === sel ? 1 : 0];
        if (lab) lab.style.color = j === sel ? SEL_ON : SEL_OFF;
      }
    });
  }
  function refreshSaved() {
    var s = loadSaved(), scr = document.querySelector(".screen.on");
    scr.querySelectorAll('svg[data-ic="bookmark"]').forEach(function (v) {
      var p = ctxPolicy(v), path = v.querySelector("path");
      if (path) path.setAttribute("fill", p && s.indexOf(p) >= 0 ? path.getAttribute("stroke") : "none");
    });
  }

  /* ---------- 라우터 ---------- */
  var cur = { key: "home", policy: null };
  var stack = [], timers = [], replacing = false;

  function routeKey() {
    var k = decodeURIComponent(location.hash.replace(/^#\/?/, "")) || "home";
    if (/^detail\/\d+$/.test(k) && D.details[+k.split("/")[1]] !== undefined) return k;
    return STATIC.indexOf(k) >= 0 ? k : "home";
  }
  function policyOf(key) {
    var m = key.match(/^detail\/(\d+)$/);
    if (m) return D.details[+m[1]];
    if (key.indexOf("docs/rent") === 0) return RENT;
    if (key.indexOf("docs/ks") === 0) return KS;
    return null;
  }
  function go(r) { if (location.hash === "#/" + r) render(); else location.hash = "#/" + r; }
  function swap(r) { replacing = true; location.replace("#/" + r); }
  function back() { if (stack.length > 1) history.back(); else go("home"); }

  window.addEventListener("hashchange", function () {
    var k = routeKey();
    if (replacing) { stack[stack.length - 1] = k; replacing = false; }
    else if (stack.length > 1 && stack[stack.length - 2] === k) stack.pop();
    else stack.push(k);
    render();
  });

  function render() {
    timers.forEach(clearTimeout); timers = [];
    var key = routeKey();
    cur = { key: key, policy: policyOf(key) };
    if (key === "vault") buildVault();
    document.querySelectorAll(".screen.on").forEach(function (e) { e.classList.remove("on"); });
    var scr = $("#" + sid(key)); scr.classList.add("on");
    setTab(scr, TABSEL[key]);
    refreshSaved();
    window.scrollTo(0, 0);
    var m = key.match(/^docs\/rent\/(\d)$/);               // 월세 서류 자동 준비: 진행 화면이 차례로 넘어간다
    if (m && +m[1] < 3) timers.push(setTimeout(function () { swap("docs/rent/" + (+m[1] + 1)); }, 1100));
  }

  /* ---------- 보관함: 저장한 혜택 수만큼 카드를 복제한다 ---------- */
  function setText(root, from, to) {
    var w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT), n;
    while ((n = w.nextNode())) if (norm(n.nodeValue) === norm(from)) n.nodeValue = to;
  }
  function deepest(root, pred) {
    var best = null;
    root.querySelectorAll("div").forEach(function (d) { if (pred(norm(d.textContent))) best = d; });
    return best;
  }
  function buildVault() {
    var live = $("#s-vault") || (function () {
      var s = document.createElement("section"); s.className = "screen"; s.id = "s-vault"; $("#app").appendChild(s); return s;
    })();
    var saved = loadSaved().filter(function (t) { return D.titles.indexOf(t) >= 0; });
    if (!saved.length) { live.innerHTML = $("#s-vault-empty").innerHTML; return; }
    live.innerHTML = $("#s-vault-tpl").innerHTML;
    var base = D.info[KS] || {};
    setText(live, "찜한 혜택 1", "찜한 혜택 " + saved.length);
    var card = deepest(live, function (t) { return t.indexOf(KS) >= 0 && t.indexOf("저장 해제") >= 0; });
    if (!card) return;
    saved.forEach(function (title) {
      var c = card.cloneNode(true), inf = D.info[title] || {};
      if (base.meta) setText(c, base.meta, inf.meta || "혜택");
      if (base.summary) setText(c, base.summary, inf.summary || " ");
      setText(c, KS, title);
      var im = c.querySelector("img"); if (im && D.thumbs[title]) im.setAttribute("src", D.thumbs[title]);
      card.parentNode.insertBefore(c, card);
    });
    card.parentNode.removeChild(card);
  }

  /* ---------- 클릭 해석 ---------- */
  function titlesIn(t) { return D.titles.filter(function (x) { return t.indexOf(x) >= 0; }); }
  function ctxPolicy(el) {
    if (cur.policy) return cur.policy;
    var screen = el.closest(".screen");
    for (var n = el; n && n !== screen; n = n.parentElement) {
      var f = titlesIn(norm(n.textContent));
      if (f.length === 1) return f[0];
      if (f.length > 1) break;
    }
    return null;
  }
  function byText(t, el) {
    var p = function () { return ctxPolicy(el); };
    if (/^[←‹]\s*(목록|보관함|준비물 다시 보기)$/.test(t) || /^(취소|자동 준비 취소)$/.test(t)) return { a: "back" };
    if (/^(▷\s*)?웹툰 보기$/.test(t)) return { a: "webtoon", p: p() };
    if (/^핵심 정보( 바로 보기 →)?$/.test(t)) return { a: "detail", p: p() };
    if (t === "저장") return { a: "save", p: p() };
    if (t === "저장 해제") return { a: "unsave", p: p() };
    if (/^내게 맞는 혜택 보기\s*›$/.test(t)) return { a: "go", r: "result" };
    if (/^(서류 준비 시작하기|신청 준비|서류 한 번에 준비하기)$/.test(t)) return { a: "docs", p: p() };
    if (/^준비 완료하기\s*→$/.test(t)) return { a: "go", r: "docs/ks/done" };
    if (t === "나중에 이어서 준비하기") return { a: "later", p: p() };
    if (/^프로필 편집\s*›?$/.test(t)) return cur.key === "profile-edit" ? { a: "noop" } : { a: "go", r: "profile-edit" };
    if (t === "적용하기") return { a: "back" };
    if (/^전체 보기\s*›$/.test(t)) return { a: "go", r: "recent" };
    if (/^혜택 탐색하기\s*→$/.test(t)) return { a: "tab", t: "탐색" };
    if (t === "맞춤 혜택") return { a: "go", r: /^(result|roadmap|combo\/)/.test(cur.key) ? "result" : "match" };
    if (t === "수혜 로드맵") return { a: "go", r: "roadmap" };
    if (t === "정보형 보기") return { a: "go", r: "explore-info" };
    if (t === "웹툰형 보기") return { a: "go", r: "explore" };
    if (t === "월세, 장학금, 취업 지원 검색") return { a: "go", r: "search-jachwi" };
    if (t === "추천 조합" || t === "생활비 절약") return { a: "go", r: "combo/living" };
    if (t === "주거·교육") return { a: "go", r: "combo/housing" };
    if (t === "취업 준비" && cur.key.indexOf("combo/") === 0) return { a: "go", r: "combo/job" };
    if (t === "교체 전후 비교하기") return { a: "go", r: cur.key === "combo/compare" ? "combo/living" : "combo/compare" };
    if (t === "첫집 정착비로 변경하기") return { a: "go", r: "combo/swapped" };
    if (t === "현재 조합 유지하기") return { a: "go", r: "combo/living" };
    if (t === "이 조합으로 신청 준비하기" || t === "이 공고들을 준비 목록에 추가하기") return { a: "toast", m: "시연용 조합이에요" };
    if (/^저장한 혜택 일정\s*›$/.test(t)) return { a: "go", r: "vault-schedule" };
    if (t === "□" && cur.key === "docs/ks/50") return { a: "go", r: "docs/ks/100" };
    if (/↗$/.test(t)) return { a: "toast", m: "공식 안내 페이지는 " + SOON };
    return null;
  }
  function byCard(n, t) {
    var f = titlesIn(t);
    if (f.length === 1 && t.length <= 260) return f[0] === cur.policy ? { a: "noop" } : { a: "detail", p: f[0] };
    if (f.length === 0 && t.length <= 60) {
      var w = D.webtoons.filter(function (x) { return t.indexOf(x) >= 0; });
      if (w.length === 1) return { a: "webtoon-card", w: w[0] };
    }
    return null;
  }
  function buttonLike(n, t) {
    var s = n.getAttribute("style") || "";
    return t.length <= 24 && /border-radius/.test(s) && /(background|outline|border)/.test(s);
  }
  function resolve(el) {
    var screen = el.closest(".screen");
    if (!screen) return null;
    // 홈 메인 그림과 그 카드의 "웹툰 보기"는 같은 인물의 웹툰(버스표 세 장)으로 간다
    var HERO = 'img[src*="hero_home"]';
    if (el.matches(HERO)) return { a: "go", r: "webtoon/bus" };
    for (var h = el; h && h !== screen; h = h.parentElement) {
      if (/^(▷\s*)?웹툰 보기$/.test(norm(h.textContent))) {
        for (var c = h.parentElement; c && c !== screen; c = c.parentElement) {
          if (norm(c.textContent).length > 80) break;
          if (c.querySelector(HERO)) return { a: "go", r: "webtoon/bus" };
        }
      }
    }
    var tb = el.closest('[style*="height: 75px"]');
    if (tb && screen.contains(tb)) {                         // 하단 탭바
      for (var q = el; q && q !== tb; q = q.parentElement) {
        var tt = norm(q.textContent);
        if (TABS.indexOf(tt) >= 0) return { a: "tab", t: tt };
      }
      return null;
    }
    for (var n = el; n && n !== screen; n = n.parentElement) {
      var t = norm(n.textContent);
      if (!t) continue;
      var r = (t.length <= 32 && byText(t, el)) || byCard(n, t);
      if (r) return r;
      if (buttonLike(n, t)) return { a: "toast", m: SOON };
    }
    return null;
  }

  /* ---------- 동작 ---------- */
  var TAB_ROUTE = { "홈": "home", "탐색": "explore", "맞춤 혜택": "match", "보관함": "vault", "MY": "my" };
  function docsRoute(p) { return p === RENT ? "docs/rent/0" : p === KS ? "docs/ks/start" : null; }
  function act(r) {
    if (!r || r.a === "noop") return;
    switch (r.a) {
      case "tab":
        if (TAB_ROUTE[r.t]) go(TAB_ROUTE[r.t]); else toast(SOON); break;
      case "back": back(); break;
      case "go": go(r.r); break;
      case "toast": toast(r.m); break;
      case "detail": {
        var i = r.p ? D.details.indexOf(r.p) : -1;
        if (i >= 0) go("detail/" + i); else toast("상세 정보는 " + SOON);
        break;
      }
      case "webtoon":
        if (r.p && D.webtoonBenefits.indexOf(r.p) >= 0) go("webtoon"); else toast("웹툰 준비 중");
        break;
      case "webtoon-card":
        var wr = D.webtoonRoute[r.w];
        if (!wr) toast("웹툰 준비 중");
        else if (wr.indexOf("detail:") === 0) act({ a: "detail", p: wr.slice(7) });
        else go(wr);
        break;
      case "docs": {
        if (cur.key === "docs/ks/start") { go("docs/ks/50"); break; }
        var d = docsRoute(r.p);
        if (d) go(d); else toast("서류 준비는 " + SOON);
        break;
      }
      case "save": {
        if (!r.p) { toast(SOON); break; }
        var s = loadSaved(), k = s.indexOf(r.p);
        if (k >= 0) { s.splice(k, 1); storeSaved(s); toast("저장을 해제했어요"); }
        else { s.push(r.p); storeSaved(s); toast("보관함에 저장했어요"); }
        refreshSaved();
        break;
      }
      case "unsave": {
        var s2 = loadSaved().filter(function (x) { return x !== r.p; });
        storeSaved(s2); toast("저장을 해제했어요"); render();
        break;
      }
      case "later": {
        if (r.p) { var s3 = loadSaved(); if (s3.indexOf(r.p) < 0) { s3.push(r.p); storeSaved(s3); } }
        toast("보관함에 담아 뒀어요"); go("vault");
        break;
      }
    }
  }

  var app = $("#app"), raf = 0;
  app.addEventListener("click", function (e) {
    var v = e.target.closest && e.target.closest(".screen") && chevronBox(e.target);
    if (v && /^지원 내용과 조건 보기$/.test(norm(v.textContent)) && (cur.key === "roadmap" || cur.key === "roadmap-expanded") && ctxPolicy(v) === KS) {
      go(cur.key === "roadmap" ? "roadmap-expanded" : "roadmap"); return;   // 국가장학금 카드만 화면이 바뀐다
    }
    if (v && norm(v.textContent) !== "교체 전후 비교하기") {   // 선택 상자: 접힘 ˅ ↔ 펼침 ˄ (비교하기 줄은 화면 이동)
      var ic = v.querySelector('svg[data-ic="chevron"]'), up = ic.getAttribute("data-up") === "1";
      ic.setAttribute("data-up", up ? "0" : "1"); ic.setAttribute("viewBox", "0 0 12 7");
      ic.innerHTML = up ? D.chevDown : D.chevUp;
      return;
    }
    act(resolve(e.target));
  });
  function chevronBox(t) {                             // 칸 안에 ˅ 아이콘이 하나뿐인 가장 작은 상자
    for (var n = t; n && n.nodeType === 1 && !n.classList.contains("screen"); n = n.parentElement) {
      var c = n.querySelectorAll('svg[data-ic="chevron"]');
      if (c.length === 1 && norm(n.textContent).length <= 20) return n;
      if (c.length > 1) return null;
    }
    return null;
  }
  app.addEventListener("mousemove", function (e) {
    if (raf) return;
    var t = e.target;
    raf = requestAnimationFrame(function () {
      raf = 0; var r = resolve(t); app.style.cursor = r && r.a !== "noop" ? "pointer" : "default";
    });
  });

  /* ---------- 입력 상자: 원본은 모양만 있어서 여기서 동작을 붙인다 (홈·맞춤 혜택, 값 공유) ---------- */
  var SIDO = ["서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종", "경기", "강원", "충북", "충남", "전북", "전남", "경북", "경남", "제주"];
  var EXTRA = [["school", "재학", ["재학", "휴학", "졸업", "해당 없음"]],
               ["job", "취업", ["재직", "구직 중", "창업 준비", "해당 없음"]],
               ["house", "주거", ["월세", "전세", "가족과 거주", "기타"]]];
  var COND_KEY = "yi_cond_v1", syncers = [];
  var cond = {};
  try { cond = JSON.parse(localStorage.getItem(COND_KEY)) || {}; } catch (e) { cond = {}; }
  function setCond(k, v) {
    cond[k] = v;
    try { localStorage.setItem(COND_KEY, JSON.stringify(cond)); } catch (e) {}
    syncers.forEach(function (f) { f(); });
  }
  function leaf(root, text) {
    return Array.prototype.filter.call(root.querySelectorAll("div"), function (d) {
      return !d.children.length && norm(d.textContent) === text;
    })[0];
  }
  function mine(el) { el.addEventListener("click", function (e) { e.stopPropagation(); }); }
  function select(key, list, empty) {
    var s = document.createElement("select");
    s.setAttribute("aria-label", empty);
    s.add(new Option(empty, ""));
    list.forEach(function (x) { s.add(new Option(x, x)); });
    s.addEventListener("change", function () { setCond(key, s.value); });
    syncers.push(function () { s.value = cond[key] || ""; });
    return s;
  }
  function initForm(scr) {
    var sido = leaf(scr, "시·도 선택");
    if (sido) {
      var box = sido; while (box && !box.querySelector('svg[data-ic="chevron"]')) box = box.parentElement;
      box.classList.add("dd"); box.appendChild(select("sido", SIDO, "시·도 선택")); mine(box);
      syncers.push(function () { sido.textContent = cond.sido || "시·도 선택"; });
    }
    var ex = leaf(scr, "예) 23 세") || leaf(scr, "예) 23");
    if (ex) {
      var inp = document.createElement("input");
      inp.className = "age"; inp.inputMode = "numeric"; inp.maxLength = 2; inp.placeholder = ex.textContent;
      inp.setAttribute("aria-label", "만 나이");
      inp.addEventListener("input", function () { inp.value = inp.value.replace(/\D/g, ""); setCond("age", inp.value); });
      syncers.push(function () { if (inp.value !== (cond.age || "")) inp.value = cond.age || ""; });
      var wrap = ex.parentElement;
      if (norm(ex.textContent) === "예) 23") wrap.style.flex = "1";   // 맞춤 혜택: 뒤에 '세'가 따로 있다
      ex.replaceWith(inp); mine(inp);
    }
    var head = leaf(scr, "소득·재학·취업·주거 조건 추가 선택") || leaf(scr, "재학·취업·주거 조건");
    if (head) {
      var row = head; while (row && !row.querySelector('svg[data-ic="chevron"]')) row = row.parentElement;
      var panel = document.createElement("div"); panel.className = "panel";
      var fields = EXTRA.slice();
      if (scr.id === "s-home") fields.unshift(["income", "소득", ["150% 이하", "150% 초과", "모름"]]);
      fields.forEach(function (f) {
        var l = document.createElement("label"); l.textContent = f[1];
        l.appendChild(select(f[0], f[2], "선택")); panel.appendChild(l);
      });
      row.after(panel); mine(panel); mine(row); row.style.cursor = "pointer";
      row.style.flexShrink = "0";
      row.addEventListener("click", function () {
        var open = panel.classList.toggle("open"), ic = row.querySelector('svg[data-ic="chevron"]');
        ic.setAttribute("viewBox", "0 0 12 7"); ic.innerHTML = open ? D.chevUp : D.chevDown;
      });
    }
    var incomes = ["150% 이하", "150% 초과", "모름"].map(function (t) { return leaf(scr, t); });
    if (incomes[0]) incomes.forEach(function (n) {
      var b = n.parentElement, v = norm(n.textContent); b.style.cursor = "pointer"; mine(b);
      b.addEventListener("click", function () { setCond("income", v); });
      syncers.push(function () {
        var on = (cond.income || "모름") === v;
        b.style.background = on ? "#173D48" : "#252529"; b.style.outline = on ? "1px solid #15BEEC" : "none";
        b.style.outlineOffset = "-1px"; n.style.color = on ? "#B8DDE7" : "#D4D4D9";
      });
    });
    var reset = leaf(scr, "초기화");
    if (reset) {
      mine(reset.parentElement); reset.parentElement.style.cursor = "pointer";
      reset.parentElement.addEventListener("click", function () {
        cond = {}; setCond("sido", ""); toast("입력한 조건을 지웠어요");
      });
    }
  }
  ["#s-home", "#s-match"].forEach(function (id) { initForm($(id)); });
  syncers.forEach(function (f) { f(); });

  /* ---------- 시작 ---------- */
  stack.push(routeKey());
  render();
})();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
