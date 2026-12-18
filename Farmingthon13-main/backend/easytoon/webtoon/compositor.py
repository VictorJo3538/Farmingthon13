"""대본 JSON + 컷 원화 → 한글 대사·정보 박스·하단 안내를 합성한 358px 고정폭 세로 PNG."""
import base64
import html
import shutil
import struct
import subprocess
from pathlib import Path

from playwright.sync_api import sync_playwright

from easytoon.webtoon import config
from easytoon.webtoon.image_client import sniff_mime

BOTTOM_NOTICE = (
    "정책 정보는 입력 자료를 기준으로 작성했습니다. "
    "신청 전 공식 공고 또는 담당 부서에서 최신 기준과 전체 요건을 확인하세요."
)
APPLY_DISCLAIMER = "신청 접수는 최종 선정이나 지급을 의미하지 않습니다."

# 디자인 규칙 색상
TEXT_DARK = "#222222"        # 밝은 대사 박스 일반 대사
BLUE_ON_LIGHT = "#174A8B"    # 밝은 배경 위 강조, 화자 이름
BLUE_ON_DARK = "#8DD6FF"     # 어두운 배경 위 강조, 카드 제목
PAGE_BG = "#121212"
CARD_BG = "#292929"

_FONT_DIR = Path(__file__).parent / "resources" / "fonts"
_FONT_EXTS = {".woff2": "woff2", ".woff": "woff", ".ttf": "truetype", ".otf": "opentype"}
_FONT_STACK = ("'WebtoonKR', 'Noto Sans KR', 'Noto Sans CJK KR', 'NanumGothic', "
               "'Malgun Gothic', 'Apple SD Gothic Neo', sans-serif")


# ---------------------------------------------------------------- 텍스트 처리

def _emphasize(text: str | None, on_dark_bg: bool) -> str:
    """HTML 이스케이프 후 **강조**를 배경에 맞는 파란 계열 span으로 바꾼다. 짝이 안 맞는 **는 지운다."""
    if not text:
        return ""
    color = BLUE_ON_DARK if on_dark_bg else BLUE_ON_LIGHT
    parts = html.escape(text, quote=True).split("**")
    if len(parts) % 2 == 0:  # 닫히지 않은 ** → 마지막 표시는 강조 없이 이어 붙임
        last = parts.pop()
        parts[-1] += last
    out = []
    for i, seg in enumerate(parts):
        out.append(f'<span class="em" style="color:{color}">{seg}</span>' if i % 2 and seg else seg)
    return "".join(out)


def _paragraphs(text_html: str) -> str:
    paras = [p.strip() for p in text_html.replace("\r\n", "\n").split("\n\n") if p.strip()]
    return "".join(f"<p>{p.replace(chr(10), '<br>')}</p>" for p in paras)


# ---------------------------------------------------------------- 블록 렌더링

def _render_dialogues(dialogues: list[dict], protagonist: str | None) -> str:
    items = []
    for d in dialogues or []:
        text = _emphasize(d.get("text"), on_dark_bg=False)
        if not text:
            continue
        speaker = d.get("speaker")
        side = "right" if speaker and protagonist and speaker != protagonist else "left"
        name = f'<div class="speaker">{html.escape(speaker)}</div>' if speaker else ""
        items.append(f'<div class="bubble {side}">{name}<div class="line">{text}</div></div>')
    return f'<div class="dialogues">{"".join(items)}</div>' if items else ""


def _render_info_box(info_box: dict | None) -> str:
    if not info_box:
        return ""
    title = _emphasize(info_box.get("title"), on_dark_bg=True)
    body = _paragraphs(_emphasize(info_box.get("body"), on_dark_bg=True))
    if not title and not body:
        return ""
    title_html = f'<div class="info-title">{title}</div>' if title else ""
    return f'<div class="info-box">{title_html}<div class="info-body">{body}</div></div>'


def _render_panel(panel: dict, img_bytes: bytes, protagonist: str | None) -> str:
    img_src = f"data:{sniff_mime(img_bytes)};base64,{base64.b64encode(img_bytes).decode()}"
    post_edit = _emphasize(panel.get("post_edit_text"), on_dark_bg=False)
    post_edit_html = f'<div class="post-edit">{post_edit}</div>' if post_edit else ""
    disclaimer = (f'<div class="apply-disclaimer">{APPLY_DISCLAIMER}</div>'
                  if panel.get("is_submission_scene") else "")
    return f"""
    <section class="panel">
      <div class="art"><img src="{img_src}" alt="">{post_edit_html}</div>
      {_render_dialogues(panel.get("dialogues"), protagonist)}
      {disclaimer}
      {_render_info_box(panel.get("info_box"))}
    </section>"""


# ---------------------------------------------------------------- 글꼴

def _find_font_file() -> Path | None:
    if config.FONT_PATH:
        p = Path(config.FONT_PATH)
        if p.suffix.lower() not in _FONT_EXTS or not p.is_file():
            raise RuntimeError(f"WEBTOON_FONT_PATH가 올바른 woff2/woff/ttf/otf 파일이 아닙니다: {p}")
        return p
    if _FONT_DIR.is_dir():
        for p in sorted(_FONT_DIR.iterdir()):
            if p.suffix.lower() in _FONT_EXTS:
                return p
    return None


def _system_has_korean_font() -> bool | None:
    """fc-list로 한글 글꼴 설치 여부 확인. 확인할 수 없으면 None."""
    if not shutil.which("fc-list"):
        return None
    try:
        out = subprocess.run(["fc-list", ":lang=ko", "family"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return bool(out.stdout.strip())


def _font_face_css() -> str:
    font = _find_font_file()
    if font:
        b64 = base64.b64encode(font.read_bytes()).decode()
        fmt = _FONT_EXTS[font.suffix.lower()]
        return (f"@font-face {{ font-family: 'WebtoonKR'; "
                f"src: url(data:font/{font.suffix[1:].lower()};base64,{b64}) format('{fmt}'); }}")
    if _system_has_korean_font() is False:
        raise RuntimeError(
            "한글 글꼴이 없어 글자가 깨집니다. `sudo apt install fonts-noto-cjk`로 설치하거나, "
            "app/webtoon/resources/fonts/에 사용 권한이 있는 한글 글꼴(woff2/ttf/otf)을 넣으세요."
        )
    return ""


# ---------------------------------------------------------------- HTML / PNG

def build_html(script: dict, panel_images: list[bytes]) -> str:
    panels = script["panels"]
    if len(panels) != len(panel_images):
        raise ValueError(f"컷 수({len(panels)})와 이미지 수({len(panel_images)})가 다릅니다.")
    protagonist = script["characters"][0]["name"] if script.get("characters") else None
    body = "".join(_render_panel(p, img, protagonist) for p, img in zip(panels, panel_images))

    return f"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8">
<style>
  {_font_face_css()}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{ background: {PAGE_BG}; }}
  body {{
    width: {config.CANVAS_WIDTH_PX}px; overflow-x: hidden;
    font-family: {_FONT_STACK};
    word-break: keep-all; overflow-wrap: anywhere;
    -webkit-font-smoothing: antialiased; padding-top: 14px;
  }}
  .panel {{ padding: 0 14px 10px; }}
  .art {{ position: relative; }}
  .art img {{ display: block; width: 100%; height: auto; border-radius: 6px; }}
  .post-edit {{
    position: absolute; left: 10px; right: 10px; bottom: 10px;
    background: rgba(255,255,255,0.93); color: {TEXT_DARK};
    font-size: 14px; line-height: 1.45; padding: 6px 10px; border-radius: 6px;
  }}
  .dialogues {{ display: flex; flex-direction: column; gap: 8px; padding: 10px 0 4px; }}
  .bubble {{
    max-width: 88%; background: #FFFFFF; color: {TEXT_DARK};
    border-radius: 14px; padding: 9px 13px; font-size: 15px; line-height: 1.5;
  }}
  .bubble.left {{ align-self: flex-start; border-top-left-radius: 4px; }}
  .bubble.right {{ align-self: flex-end; border-top-right-radius: 4px; }}
  .speaker {{ color: {BLUE_ON_LIGHT}; font-weight: 700; font-size: 14px; margin-bottom: 2px; }}
  .em {{ font-weight: 700; }}
  .apply-disclaimer {{
    margin: 8px 0 0; padding: 8px 12px; border: 1px solid #3A3A3A; border-radius: 8px;
    color: #E6E6E6; font-size: 14px; line-height: 1.5; text-align: center;
  }}
  .info-box {{ background: {CARD_BG}; border-radius: 12px; padding: 16px; margin: 10px 0 8px; }}
  .info-title {{ color: {BLUE_ON_DARK}; font-size: 16px; font-weight: 700; line-height: 1.4; margin-bottom: 10px; }}
  .info-body {{ color: #FFFFFF; font-size: 15px; line-height: 1.65; }}
  .info-body p + p {{ margin-top: 10px; }}
  .bottom-notice {{
    margin: 14px 14px 0; padding: 18px 2px 26px; border-top: 1px solid #2E2E2E;
    color: #CFCFCF; font-size: 14px; line-height: 1.6; text-align: center;
  }}
</style></head>
<body>
{body}
  <div class="bottom-notice">{BOTTOM_NOTICE}</div>
</body></html>"""


def _png_size(path: str) -> tuple[int, int]:
    with open(path, "rb") as f:
        head = f.read(24)
    return struct.unpack(">II", head[16:24])


def render_webtoon_png(script: dict, panel_images: list[bytes], output_path: str) -> str:
    """가로 정확히 358px, 세로 가변 PNG로 렌더링 (Chromium sRGB, 배율 1)."""
    page_html = build_html(script, panel_images)
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--force-color-profile=srgb"])
        try:
            page = browser.new_page(
                viewport={"width": config.CANVAS_WIDTH_PX, "height": 800}, device_scale_factor=1
            )
            page.set_content(page_html, wait_until="load")
            page.evaluate("() => document.fonts.ready.then(() => true)")
            page.screenshot(path=output_path, full_page=True, type="png")
        finally:
            browser.close()

    width, _ = _png_size(output_path)
    if width != config.CANVAS_WIDTH_PX:
        raise RuntimeError(f"출력 폭이 {width}px입니다 ({config.CANVAS_WIDTH_PX}px이어야 함).")
    return output_path
