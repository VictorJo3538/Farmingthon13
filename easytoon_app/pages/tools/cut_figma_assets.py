"""피그마 내보내기 PNG에서 이미지를 잘라 pages/img/figma/에 WebP로 저장한다. 몇 번 실행해도 결과가 같다."""
import sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]          # easytoon_app/
SCR = ROOT / "figma_export" / "screens"
OUT = ROOT / "pages" / "img" / "figma"
PREVIEW = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "figma_export" / "_cut_preview.png"
OUT.mkdir(parents=True, exist_ok=True)

BEN = [("b_rent", "01_05", 26, 353), ("b_meal", "01_05", 26, 477), ("b_ks", "03_01", 41, 856),   # 홈(01)은 다른 그림이지만 D4: 혜택당 한 장, 표의 출처를 따른다
       
       ("b_climate", "01_05", 26, 725), ("b_wing", "02_04", 41, 331), ("b_allow", "01_05", 26, 973),
       ("b_naeil", "01_05", 26, 1097)]
WEB = [("w_restart", "01_04", 16, 346), ("w_med", "01_04", 138, 346), ("w_oven", None, 0, 0),
       ("w_bus", "01_04", 261, 346), ("w_room", "01_04", 16, 571), ("w_suit", "01_04", 138, 571),
       ("w_orange", "01_04", 261, 571), ("w_exam", "01_04", 16, 796), ("w_receipt", "05_05", 120, 560)]
BIG = [("hero_home", "01_01", 16, 175, 358, 205), ("d_rent", "04_01", 31, 186, 328, 185),
       ("d_meal", "04_02", 31, 186, 328, 185), ("d_ks", "04_03", 31, 186, 328, 185),
       ("d_climate", "04_04", 31, 186, 328, 185), ("d_wing", "04_05", 31, 186, 328, 185)]
STORY = [("story_oven", "05_02"), ("story_bus", "05_03"), ("story_room", "05_04"), ("story_receipt", "05_05"),
         ("story_orange", "05_06"), ("story_exam", "05_07"), ("story_med", "05_08")]


def load(n):
    return Image.open(SCR / f"{n}.png").convert("RGB")


def save(im, name):
    im.save(OUT / f"{name}.webp", "WEBP", quality=90)
    print(f"{name}.webp {im.size}")


made = []
for n, src, x, y in BEN:
    im = load(src).crop((x, y, x + 72, y + 92)); save(im, n); made.append(im)
for n, src, x, y in WEB:
    im = (Image.open(ROOT / "figma_export" / "extra" / "w_oven_이전피그마.png").convert("RGB") if src is None
          else load(src).crop((x, y, x + 113, y + 149)))
    if im.size != (113, 149):
        im = im.crop((0, 0, 113, 149))
    save(im, n); made.append(im)
for n, src, x, y, w, h in BIG:
    im = load(src).crop((x, y, x + w, y + h)); save(im, n); made.append(im)
for n, src in STORY:
    h = 4070 if src == "05_08" else 4102
    im = load(src).crop((0, 233, 390, 233 + h)); save(im, n)
    made.append(im.resize((97, h // 4)))

# 확인용 모음(임시 폴더)
W = 1400; x = y = rowh = 0; pos = []
for im in made:
    if x + im.width > W: x, y, rowh = 0, y + rowh + 6, 0
    pos.append((x, y)); x += im.width + 6; rowh = max(rowh, im.height)
sheet = Image.new("RGB", (W, y + rowh), (255, 0, 255))
for im, p in zip(made, pos): sheet.paste(im, p)
sheet.save(PREVIEW); print("preview:", PREVIEW, "files:", len(list(OUT.glob("*.webp"))))
