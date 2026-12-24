# -*- coding: utf-8 -*-
"""コマンドの実行結果を、ターミナル風の PNG 画像にする（docs/img の画面例を作るため）

必要なもの: Google Chrome または Microsoft Edge、Pillow（python -m pip install Pillow）

例:
    python scripts/screenshot.py docs/img/pandas.png --prompt "python pydoko.py pandas" -- python pydoko.py pandas
    python scripts/screenshot.py out.png --cwd C:\\work --replace "C:\\Users\\me=C:\\Users\\you" -- python pydoko.py

コマンドは FORCE_COLOR=1 で実行し、色もそのまま画像にします。
--replace で、画像に出したくないパス（ユーザー名など）を置き換えられます。
"""
import argparse
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata

COLORS = {"31": "#ff7b72", "32": "#7ee787", "33": "#e3b341", "36": "#79c0ff"}
BG, BAR, FG, DIM = "#161f29", "#233140", "#e6edf3", "#8b98a5"
# 英数字は ¥ にならない欧文の等幅フォント、日本語はその後ろのフォントで出す
FONT = "'Cascadia Mono',Consolas,Menlo,'DejaVu Sans Mono','BIZ UDGothic','Noto Sans Mono CJK JP','Hiragino Sans',monospace"


def find_browser():
    names = ["chrome", "google-chrome", "chromium", "msedge", "microsoft-edge"]
    paths = [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
             r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
             "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
    for n in names:
        if shutil.which(n):
            return shutil.which(n)
    return next((p for p in paths if os.path.isfile(p)), None)


def width(s):
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in s)


def ansi_to_html(text):
    out, open_spans = [], 0
    for part in re.split(r"(\x1b\[[0-9;]*m)", text):
        m = re.match(r"\x1b\[([0-9;]*)m", part)
        if not m:
            out.append(html.escape(part))
            continue
        code = m.group(1)
        if code in ("", "0"):
            out.append("</span>" * open_spans)
            open_spans = 0
            continue
        style = []
        for c in code.split(";"):
            if c == "1":
                style.append("font-weight:700")
            elif c == "2":
                style.append("color:%s" % DIM)
            elif c in COLORS:
                style.append("color:%s" % COLORS[c])
        out.append('<span style="%s">' % ";".join(style))
        open_spans += 1
    return "".join(out) + "</span>" * open_spans


def page(title, prompt, body):
    return """<!doctype html><meta charset="utf-8"><style>
html,body{margin:0;background:#fff}
.t{display:inline-block;margin:24px;background:%(bg)s;border-radius:12px;overflow:hidden;box-shadow:0 10px 30px rgba(15,30,45,.25)}
.bar{background:%(bar)s;height:38px;display:flex;align-items:center;gap:8px;padding:0 16px;color:%(dim)s;font:14px/1 'Segoe UI',sans-serif}
.dot{width:12px;height:12px;border-radius:50%%;background:#3d4d5e}.bar b{font-weight:400;margin-left:10px}
pre{margin:0;padding:20px 26px 24px;color:%(fg)s;font:15px/1.65 %(font)s;white-space:pre}
.p{color:#7ee787}</style>
<div class="t"><div class="bar"><span class="dot"></span><span class="dot"></span><span class="dot"></span><b>%(title)s</b></div>
<pre>%(prompt)s%(body)s</pre></div>""" % dict(bg=BG, bar=BAR, fg=FG, dim=DIM, font=FONT, title=html.escape(title),
                                           prompt=('<span class="p">&gt;</span> <b>%s</b>\n\n' % html.escape(prompt)) if prompt else "",
                                           body=body)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", help="出力する PNG")
    ap.add_argument("--prompt", default="", help="1行目に表示するコマンド")
    ap.add_argument("--title", default="pydoko", help="ウィンドウの題名")
    ap.add_argument("--cwd", help="コマンドを実行するフォルダ")
    ap.add_argument("--replace", action="append", default=[], metavar="OLD=NEW", help="出力の文字を置き換える（何度でも）")
    argv = sys.argv[1:]
    i = argv.index("--") if "--" in argv else len(argv)
    a, cmd = ap.parse_args(argv[:i]), argv[i + 1:]
    if not cmd:
        ap.error("実行するコマンドを -- のあとに書いてください")
    try:
        from PIL import Image, ImageChops
    except ImportError:
        sys.exit("Pillow が必要です: python -m pip install Pillow")
    browser = find_browser()
    if not browser:
        sys.exit("Chrome または Edge が見つかりません")

    env = dict(os.environ, FORCE_COLOR="1", PYTHONIOENCODING="utf-8")
    env.pop("NO_COLOR", None)
    text = subprocess.run(cmd, cwd=a.cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout.decode("utf-8", "replace")
    for r in sorted(a.replace, key=lambda r: -len(r.split("=", 1)[0])):
        old, new = r.split("=", 1)
        text = text.replace(old, new)
    text = text.replace("\r\n", "\n").replace("\r", "").rstrip("\n")
    plain = re.sub(r"\x1b\[[0-9;]*m", "", text)
    cols = max([width(line) for line in plain.splitlines()] + [width(a.prompt) + 2, 40])
    rows = len(plain.splitlines()) + (2 if a.prompt else 0)
    w, h = int(cols * 8.6) + 160, int(rows * 26) + 400

    with tempfile.TemporaryDirectory() as d:
        src, png = os.path.join(d, "t.html"), os.path.join(d, "t.png")
        with open(src, "w", encoding="utf-8") as f:
            f.write(page(a.title, a.prompt, ansi_to_html(text)))
        subprocess.run([browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=2",
                        "--window-size=%d,%d" % (w, h), "--screenshot=" + png, "file:///" + src.replace("\\", "/")],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        im = Image.open(png).convert("RGB")
        box = ImageChops.difference(im, Image.new("RGB", im.size, (255, 255, 255))).getbbox()
        if box:                                  # 影を少し残して、白い余白を切る
            m = 20
            im = im.crop((max(0, box[0] - m), max(0, box[1] - m), min(im.width, box[2] + m), min(im.height, box[3] + m)))
        im.save(a.out, optimize=True)
    print("%s  %dx%d" % (a.out, im.width, im.height))


if __name__ == "__main__":
    main()
