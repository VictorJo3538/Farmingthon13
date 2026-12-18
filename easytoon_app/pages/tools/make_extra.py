"""
pages/extra/*.html(새 화면 18개)을 01~07.html 원본에서 만들어 낸다. 원본은 읽기만 한다. 몇 번 실행해도 결과가 같다.

    python easytoon_app/pages/tools/make_extra.py

작업지시서 4-1~4-8을 그대로 옮긴 것이다. 새 CSS 클래스는 없고, 기존 화면의 style 문자열을 복사해 글만 바꾼다.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]          # pages/
sys.path.insert(0, str(HERE))
import build_app as B                                # noqa: E402  (blocks, set_others, CYCLE 재사용)

OUT = HERE / "extra"
OUT.mkdir(exist_ok=True)
FF = "font-family: Noto Sans KR; "                   # 빌드에서 Pretendard로 바뀐다


# ---------------------------------------------------------------- 원본 읽기·줄 단위 도구
def src(f: str, i: int) -> list:
    s = (HERE / f).read_text(encoding="utf-8", newline="").replace("\r", "")
    a, e = B.blocks(s)[i]
    return (s[a:e] if e else s[a:]).split("\n")


def ind(l: str) -> int:
    return len(l) - len(l.lstrip())


def end_of(L: list, i: int) -> int:
    """i번째 줄에서 시작하는 요소의 마지막 줄 번호(들여쓰기가 같은 </div>)."""
    l = L[i]
    if "</div>" in l or l.lstrip().startswith("<img"):
        return i
    pad = " " * ind(l)
    for j in range(i + 1, len(L)):
        if L[j] == pad + "</div>":
            return j
    raise ValueError(f"닫는 태그를 찾지 못함: 줄 {i}")


def children(L: list, i: int) -> list:
    out, c, e = [], i + 1, end_of(L, i)
    while c < e:
        ce = end_of(L, c)
        out.append((c, ce))
        c = ce + 1
    return out


def find(L: list, text: str, start: int = 0) -> int:
    return next(i for i in range(start, len(L)) if text in L[i])


def text_of(L: list, s: int, e: int) -> str:
    return " ".join(t.strip() for t in re.findall(r">([^<>]+)<", "\n".join(L[s:e + 1])) if t.strip())


def write(name: str, L: list) -> None:
    (OUT / name).write_text("\n".join(L).rstrip("\n") + "\n", encoding="utf-8", newline="\n")
    print("  extra/" + name)


HOME = src("01.html", 0)
TAB_I = find(HOME, "height: 75px")
TABBAR = HOME[TAB_I:end_of(HOME, TAB_I) + 1]         # 하단 탭바(선택 탭은 앱 JS가 정한다)
CARD_I = find(HOME, "서울 기후동행패스")
while "height: 112px" not in HOME[CARD_I]:
    CARD_I -= 1
CARD_TPL = "\n".join(HOME[CARD_I:end_of(HOME, CARD_I) + 1])   # 한눈에 보는 혜택 가로 카드


def benefit_card(meta: str, title: str, summary: str) -> str:
    return (CARD_TPL.replace("교통  ·  조건 확인", meta).replace("서울 기후동행패스", title)
            .replace("청년 월 교통비 30% 환급 기준 적용.<br/>이용 실적 등 조건 확인", summary))


def finish(head: list) -> list:
    return head + TABBAR + ["</div>"]


# ---------------------------------------------------------------- 4-1~4-3 탐색
E = src("01.html", 3)
E_TAB = find(E, "height: 75px")                      # 여기서 잘려 있다. 탭바 앞(완결된 카드 끝)까지만 쓴다
explore = finish(E[:E_TAB])
write("explore.html", explore)

BEN = [("주거  ·  모집 마감", "서울시 청년월세지원", "생애 1회, 최대 240만 원"),
       ("생활  ·  조건 확인", "천원의 아침밥", "학생 부담 한 끼 1,000원"),
       ("교육  ·  1월 7일 마감", "2027년 1학기 국가장학금", "유형과 학자금 지원구간 등에 따라 차등 지원"),
       ("교통  ·  조건 확인", "서울 기후동행패스", "청년 월 교통비 30% 환급 기준 적용.<br/>이용 실적 등 조건 확인"),
       ("취업  ·  조건 확인", "서울 취업날개", "면접 정장 등 1회 3박 4일, 연 최대 10회 무료"),
       ("취업  ·  모집 마감", "서울 청년수당", "월 50만 원씩 최대 6개월, 생애 1회"),
       ("교육  ·  조건 확인", "국민내일배움카드", "5년간 훈련비 300만~500만 원 한도")]


def explore_info(cards: list, count: int, search: str = None, chip: str = "전체") -> list:
    g = next(i for i, l in enumerate(E) if "padding-top: 5px" in l and "gap: 19px" in l)
    ge = end_of(E, g)
    head = [l.replace("정보형 보기", "웹툰형 보기").replace("관련 혜택 7개", f"관련 혜택 {count}개") for l in E[:g]]
    if search:
        i = find(head, "월세, 장학금, 취업 지원 검색")
        head[i] = head[i].replace("월세, 장학금, 취업 지원 검색", search).replace(
            "color: var(--color-icon-muted, #B5B5BD)", "color: var(--color-text-white, white)")
        head.insert(i + 1, f'        <div style="color: var(--color-icon-muted, #B5B5BD); font-size: 18px; {FF}font-weight: 500; '
                           f'line-height: 22px; word-wrap: break-word">×</div>')
        a, b = find(head, ">전체<") - 1, find(head, ">주거<") - 1       # 칩 선택을 옮긴다
        SEL, OFF = "background: var(--color-brand-button, #07A0CC)", "background: var(--color-surface-raised, #252529)"
        head[a] = head[a].replace(SEL, OFF); head[b] = head[b].replace(OFF, SEL)
        TX, WH = "color: var(--color-text-primary, #FAFAFC)", "color: var(--color-text-white, white)"
        head[a + 1] = head[a + 1].replace(TX, WH); head[b + 1] = head[b + 1].replace(WH, TX)
    box = ['    <div style="align-self: stretch; padding-top: 5px; flex-direction: column; justify-content: flex-start; '
           'align-items: flex-start; gap: 10px; display: flex">'] + cards + ["    </div>"]
    return finish(head + box + E[ge + 1:E_TAB])


write("explore_info.html", explore_info([benefit_card(*b) for b in BEN], 7))
write("search_jachwi.html", explore_info([benefit_card(*BEN[0])], 1, search="서울에서 자취를 시작했어", chip="주거"))

# ---------------------------------------------------------------- 4-4 경기 결과
R2 = [l.replace("서울   ·   만 23세", "경기   ·   만 23세") for l in src("02.html", 3)]
a, b = find(R2, "기본 조건 일치"), find(R2, "추가 확인 필요")
write("result_gg.html", R2[:a] + R2[b:])

# ---------------------------------------------------------------- 4-7 로드맵 펼침 / 4-8 저장 일정
R = src("03.html", 0)
W = 1                                                 # 내용 래퍼(두 번째 줄)
kids = children(R, W)
wrap_end = end_of(R, W)
tail = R[wrap_end:]                                   # 래퍼 닫기 + 탭바 + 바깥 닫기
head2 = R[:W + 1]


def kid(k): return R[k[0]:k[1] + 1]


h_close = next(k for k in kids if text_of(R, *k) == "마감 전에 확인하세요")
ks_card = kids[kids.index(h_close) + 1]
ck = children(R, ks_card[0])                          # 항목, 지원 내용 줄, 수혜 상자, 버튼 줄
assert "국가장학금" in text_of(R, *ck[0]) and "지원 내용과 조건 보기" in text_of(R, *ck[1]), "첫 카드 구조가 달라졌습니다"
gray = (f'      <div style="align-self: stretch; color: var(--color-text-placeholder, #BCBCC6); font-size: 13px; {FF}'
        f'font-weight: 500; line-height: 18.85px; word-wrap: break-word">%s</div>')
row = [l.replace("outline-offset: -0.80px\"></div>", "outline-offset: -0.80px; --up: 1\"></div>") for l in kid(ck[1])]
card_new = (R[ks_card[0]:ks_card[0] + 1] + kid(ck[0]) + row + kid(ck[3]) + kid(ck[2])
            + [gray % t for t in ("유형과 학자금 지원구간 등에 따라 차등 지원", "신입생·재학생·편입생·재입학생·복학생 등", "유형별 성적 기준 확인")]
            + [R[ks_card[1]]])
out = []
for k in kids:
    out += card_new if k == ks_card else kid(k)
write("roadmap_expanded.html", head2 + out + tail)

# 4-8: 저장한 혜택 일정 = 03 첫 화면 + 07의 WELFLIX 로고·제목
S = src("07.html", 9)
sk, c = [], 2                                         # 잘린 화면이라 래퍼 닫기가 없다. 앞의 완결된 요소 3개(로고·제목·부제)만 쓴다
for _ in range(3):
    sk.append((c, end_of(S, c))); c = sk[-1][1] + 1
sched_head = S[sk[0][0]:sk[0][1] + 1] + S[sk[1][0]:sk[1][1] + 1] + S[sk[2][0]:sk[2][1] + 1]
assert "WELFLIX" in sched_head[1] and "저장한 혜택 일정" in "".join(sched_head)
cal = next(k for k in kids if "신청·수혜 기간" in text_of(R, *k))
naeil = next(k for k in kids if "국민내일배움카드" in text_of(R, *k) and "지원 내용과 조건 보기" in text_of(R, *k))
write("vault_schedule.html", head2 + sched_head + kid(cal) + kid(h_close) + kid(ks_card) + kid(naeil) + tail)

# ---------------------------------------------------------------- 4-5 추천 조합
logo, title, tabs = kids[0], kids[1], kids[2]
HEAD = head2 + kid(logo) + kid(title)
tabs_l = kid(tabs)
ra, rb = find(tabs_l, ">수혜 로드맵<") - 1, find(tabs_l, ">추천 조합<") - 1
SELB, OFFB = "background: var(--color-brand-button, #07A0CC)", "background: var(--color-surface-raised, #252529)"
TXP, TXG = "color: var(--color-text-primary, #FAFAFC)", "color: var(--color-text-placeholder, #BCBCC6)"
tabs_l[ra] = tabs_l[ra].replace(SELB, OFFB); tabs_l[rb] = tabs_l[rb].replace(OFFB, SELB)
tabs_l[ra + 1] = tabs_l[ra + 1].replace(TXP, TXG); tabs_l[rb + 1] = tabs_l[rb + 1].replace(TXG, TXP)
HEAD += tabs_l

W_, M_, P_ = "var(--color-text-white, white)", "var(--color-text-muted, #B4B4BE)", "var(--color-text-placeholder, #BCBCC6)"
CTRL, RAISED, BTN = "var(--color-surface-control, #3A3A40)", "var(--color-surface-raised, #252529)", "var(--color-brand-button, #07A0CC)"


def d(style: str, inner: str = "") -> str:
    return f'<div style="{style}">{inner}</div>'


def t(size: int, weight: int, color: str, text: str, lh: float = None, extra: str = "") -> str:
    lh = lh or round(size * 1.45, 2)
    return d(f"{extra}color: {color}; font-size: {size}px; {FF}font-weight: {weight}; line-height: {lh}px; word-wrap: break-word", text)


def button(label: str, bg: str) -> str:
    return d(f"align-self: stretch; min-height: 42px; padding: 11px 5px; background: {bg}; border-radius: 10px; "
             f"justify-content: center; align-items: center; display: inline-flex",
             t(14, 700, "var(--color-text-primary, #FAFAFC)", label, 20.3, "flex: 1 1 0; text-align: center; "))


def chip(label: str, on: bool) -> str:
    return d(f"flex: 1 1 0; height: 42px; background: {W_ if on else RAISED}; border-radius: 10px; justify-content: center; "
             f"align-items: center; display: flex",
             t(14, 700, "var(--color-text-on-light, #151515)" if on else P_, label, 20, "text-align: center; "))


def item(name, desc, amount, img) -> str:
    return d("align-self: stretch; align-items: center; gap: 12px; display: flex",
             f'<img style="width: 44px; height: 56px; border-radius: 8px; object-fit: cover; flex-shrink: 0" src="img/figma/{img}.webp" />'
             + d("flex: 1 1 0; flex-direction: column; gap: 2px; display: flex",
                 t(16, 700, W_, name, 23) + t(13, 500, M_, desc, 18))
             + t(16, 700, W_, amount, 23, "flex-shrink: 0; "))


def chevron(up: bool) -> str:
    return d("width: 20px; height: 20px; justify-content: center; align-items: center; display: flex",
             f'<div style="width: 10px; height: 5px; outline: 1.60px var(--color-icon-chevron, #CEBCC2) solid; '
             f'outline-offset: -0.80px{"; --up: 1" if up else ""}"></div>')


def notice(text: str, up: bool) -> str:
    return (t(16, 700, W_, text, 23)
            + t(14, 500, P_, "두 주거 혜택은 하나만 선택할 수 있어요.", 20)
            + d("align-self: stretch; align-items: center; gap: 8px; display: inline-flex",
                t(14, 700, "var(--color-brand-primary, #0EA4CD)", "교체 전후 비교하기", 20, "flex: 1 1 0; ") + chevron(up)))


def compare_box() -> str:
    def side(bg, lab, name, per, total, bold):
        return d(f"flex: 1 1 0; padding: 10px; background: {bg}; border-radius: 12px; flex-direction: column; gap: 3px; display: flex",
                 t(12, 500, M_, lab, 17) + t(15, 700, W_, name, 22) + t(13, 500, M_, per, 18) + t(14, 700 if bold else 500, W_, total, 20))
    return d("align-self: stretch; align-items: stretch; gap: 8px; display: inline-flex",
             side("#3A3A40", "현재 선택", "자립 월세비", "월 20만 원 × 12개월", "총 360만 원", True)
             + side("#173E48", "교체 후", "첫집 정착비", "월 50만 원 × 6개월", "총 420만 원", False))


def combo(fname, sel, group, total, items, note=None, compare=False):
    chips = d("align-self: stretch; gap: 8px; display: flex", "".join(chip(c, c == sel) for c in ("생활비 절약", "주거·교육", "취업 준비")))
    banner = d("align-self: stretch; padding: 17px; background: linear-gradient(270deg, #0D2F39 0%, #01191F 100%); "
               "flex-direction: column; gap: 6px; display: flex",
               t(13, 700, "var(--color-brand-light, #B8DDE7)", f"{group} · 예상 총 지원금", 18.85)
               + t(28, 700, "var(--color-text-primary, #FAFAFC)", f"최대 {total}", 36)
               + t(13, 500, "var(--color-brand-light, #B8DDE7)", "혜택 3개 · 시연용 예시", 18.85))
    body = "".join(item(*i) for i in items)
    if note:
        body += notice(note[0], compare)
        if compare:
            body += compare_box() + button("첫집 정착비로 변경하기", CTRL) + t(14, 500, P_, "현재 조합 유지하기", 20, "align-self: stretch; text-align: center; ")
    body += button("이 조합으로 신청 준비하기", BTN)
    body += t(12, 500, M_, "시연용 혜택과 금액이에요.<br/>실제 신청이나 수혜에는 영향이 없어요.", 18, "align-self: stretch; ")
    card = d(f"align-self: stretch; background: {RAISED}; border-radius: 17px; overflow: hidden; flex-direction: column; display: flex",
             banner + d("align-self: stretch; padding: 15px; flex-direction: column; gap: 12px; display: flex", body))
    real = [benefit_card(*BEN[i]) for i in (2, 4, 6)]
    tail_html = (t(18, 700, "var(--color-text-primary, #FAFAFC)", "내 조건에 맞는 실제 공고", 27, "align-self: stretch; ")
                 + t(13, 500, P_, "중복 수혜 여부는 공고별로 확인해 주세요.", 18.85, "align-self: stretch; ")
                 + d("align-self: stretch; flex-direction: column; gap: 10px; display: flex", "\n".join(real))
                 + button("이 공고들을 준비 목록에 추가하기", CTRL))
    write(fname, HEAD + [chips, card, tail_html] + ["  </div>"] + TABBAR + ["</div>"])


A1 = ("자립 월세비", "월 20만 원 × 12개월", "240만 원", "b_rent")
A2 = ("첫집 정착비", "월 50만 원 × 6개월", "300만 원", "b_rent")
BUS = ("통학 교통비", "연 20만 원", "20만 원", "b_climate")
LIFE = ("생활비 지원", "월 10만 원 × 10개월", "100만 원", "b_meal")
EDU = ("직무 교육비", "수강료 최대 80만 원", "80만 원", "b_naeil")
NOTE_UP = ("첫집 정착비로 바꾸면 총액이 60만 원 늘어요",)
NOTE_BACK = ("자립 월세비로 바꾸면 6개월 더 길게 받아요",)
combo("combo_living.html", "생활비 절약", "생활비 절약", "360만 원", [A1, BUS, LIFE], NOTE_UP)
combo("combo_compare.html", "생활비 절약", "생활비 절약", "360만 원", [A1, BUS, LIFE], NOTE_UP, compare=True)
combo("combo_swapped.html", "생활비 절약", "생활비 절약", "420만 원", [A2, BUS, LIFE], NOTE_BACK)
combo("combo_housing.html", "주거·교육", "주거·교육", "480만 원", [A2, LIFE, EDU], NOTE_BACK)
combo("combo_job.html", "취업 준비", "취업 준비", "130만 원",
      [("면접 활동비", "회당 5만 원 × 6회", "30만 원", "b_wing"), EDU, BUS])

# ---------------------------------------------------------------- 4-6 웹툰 7편
WEBS = [  # 파일, 제목, 분류, 정책명, 부제, 본문
    ("oven", "오븐은 딱 맞는데?", "창업 지원", "음성군 청년창업 지원사업", "2026년 사업계획서 첨부 · 접수 여부 확인 필요 · 가상 이야기"),
    ("bus", "버스표 세 장", "취업 지원", "음성군 청년면접수당 지원사업", "2026년 사업계획서 첨부 · 접수 여부 확인 필요 · 가상 이야기"),
    ("room", "한 칸에 다 적었는데", "주거 지원", "음성군 청년월세 지원사업", "2026년 추진계획 첨부 · 접수 여부 확인 필요 · 가상 이야기"),
    ("receipt", "책갈피가 된 영수증", "취업 지원", "강북구 청년·어학 자격시험 응시료 지원", "2026년 신청 안내 · 접수 여부 확인 필요 · 가상 이야기"),
    ("orange", "주황색 파일 못 봤어?", "주거 지원", "강남구 신혼부부 청년 전월세 대출이자 지원사업", "신청 기간 확인 필요 · 가상 이야기"),
    ("exam", "시험 두 번 봤을 뿐인데", "취업 지원", "동대문구 청년 취업 자격취득 활동 지원사업", "2025년 11월 이후 응시자 대상 · 접수 여부 확인 필요 · 가상 이야기"),
    ("med", "이번 달도 약값을 빼면", "건강 지원", "성동구 청년 등 탈모 치료 지원", "2026년 연령 기준 · 접수 여부 확인 필요 · 가상 이야기"),
]
VALUE = "웹툰 속 안내와 공식 공고에서 확인해 주세요."
for key, title_, cat, policy, sub in WEBS:
    L = src("05.html", 0)
    txt = "\n".join(L)

    def once(old, new):
        global txt
        assert txt.count(old) >= 1, old
        txt = txt.replace(old, new, 1)

    once("금융 지원  /  학자금대출 신용회복 지원", f"{cat}  /  {policy}")
    once(">다시, 첫 문장부터<", f">{title_}<")                      # 첫 번째 = 머리 제목
    once("2026년 공고 기준 · 접수 여부 확인 필요 · 가상 이야기", sub)
    once("청년 부실채무자 신용회복 지원사업", policy)
    once('<img style="width: 326px; height: auto" src="img/credit.webp" />',
         f'<img style="width: 390px; height: auto; display: block; margin-left: -16px" src="img/figma/story_{key}.webp" />')
    L = txt.split("\n")
    for label in ("지원 내용", "지원 대상", "신청 및 이용 기간"):
        i = find(L, f">{label}<") + 1
        L[i] = re.sub(r">[^<]*(?:<br/>[^<]*)*</div>$", f">{VALUE}</div>", L[i])
    k = B.CYCLE.index(title_)
    write(f"webtoon_{key}.html", B.set_others("\n".join(L), [B.CYCLE[(k + dd) % len(B.CYCLE)] for dd in (1, 2, 3)]).split("\n"))

print("완료:", len(list(OUT.glob("*.html"))), "개")
