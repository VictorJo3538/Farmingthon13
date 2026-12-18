"""팀원 공유용 폴더(파밍톤/청년이지툰_UI)와 zip을 app.html에서 다시 만든다. build_app.py 다음에 실행."""
import base64
import shutil
from pathlib import Path

pages = Path(__file__).resolve().parents[1]
root = pages.parents[1]
out = root / "청년이지툰_UI"

html = (pages / "app.html").read_text(encoding="utf-8")
for name in ("BlackHanSans-Regular.ttf", "PretendardVariable.ttf"):
    url = f'url("../fonts/{name}")'
    assert html.count(url) == 1, url
    data = base64.b64encode((pages.parent / "fonts" / name).read_bytes()).decode()
    html = html.replace(url, f'url("data:font/ttf;base64,{data}")')

shutil.copytree(pages / "img" / "figma", out / "img" / "figma", dirs_exist_ok=True)
shutil.copy2(pages / "img" / "credit.webp", out / "img" / "credit.webp")
(out / "index.html").write_text(html, encoding="utf-8", newline="\n")
shutil.make_archive(str(out), "zip", root, out.name)
print("갱신:", out)
