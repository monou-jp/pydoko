#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pydoko - 「pip install したのに ModuleNotFoundError」の原因を調べるツール

使い方:
    python pydoko.py               使われている Python・pip と、入っている Python の一覧を出す
    python pydoko.py requests      requests がどの Python に入っているか、どう入れればよいかを出す
"""
from __future__ import print_function

import argparse
import glob
import json
import os
import re
import subprocess
import sys

__version__ = "1.0.0"
WIN = os.name == "nt"

# import 名 -> pip の名前
PIP_NAME = {
    "PIL": "Pillow", "yaml": "PyYAML", "bs4": "beautifulsoup4", "cv2": "opencv-python", "dotenv": "python-dotenv", "MySQLdb": "mysqlclient",
    "sklearn": "scikit-learn", "skimage": "scikit-image", "docx": "python-docx", "pptx": "python-pptx", "dateutil": "python-dateutil", "jwt": "PyJWT", "Crypto": "pycryptodome",
    "fitz": "PyMuPDF", "serial": "pyserial", "win32api": "pywin32", "win32com": "pywin32", "win32gui": "pywin32", "magic": "python-magic", "usb": "pyusb", "OpenSSL": "pyOpenSSL",
    "google.generativeai": "google-generativeai", "attr": "attrs", "git": "GitPython", "psycopg2": "psycopg2-binary", "wx": "wxPython", "zmq": "pyzmq", "Xlib": "python-xlib", "ldap": "python-ldap", "pkg_resources": "setuptools",
}
REMOVED = {"cgi": "3.13", "cgitb": "3.13", "crypt": "3.13", "imghdr": "3.13", "telnetlib": "3.13", "pipes": "3.13", "imp": "3.12", "distutils": "3.12", "asyncore": "3.12", "asynchat": "3.12", "smtpd": "3.12"}

PROBE = r"""
import sys, json, os
def main(name):
    sys.path[:] = [p for p in sys.path if p not in ('', os.getcwd())]
    import sysconfig, site
    r = {'exe': sys.executable, 'ver': '%d.%d.%d' % sys.version_info[:3], 'venv': sys.prefix != getattr(sys, 'base_prefix', sys.prefix), 'bits': 64 if sys.maxsize > 2**32 else 32,
         'prefix': sys.prefix, 'site': sysconfig.get_paths()['purelib'], 'user': site.ENABLE_USER_SITE and site.getusersitepackages() or '',
         'managed': os.path.exists(os.path.join(sysconfig.get_paths()['stdlib'], 'EXTERNALLY-MANAGED')), 'found': None, 'version': '', 'builtin': False}
    import importlib.util as u
    try: r['pip'] = u.find_spec('pip') is not None
    except Exception: r['pip'] = False
    if name:
        top = name.split('.')[0]
        r['builtin'] = top in sys.builtin_module_names or top in getattr(sys, 'stdlib_module_names', ())
        try:
            s = u.find_spec(top)
            if s: r['found'] = s.origin if s.origin and s.origin != 'namespace' else (list(s.submodule_search_locations or []) or ['built-in'])[0]
        except Exception as e: r['error'] = str(e)
        try:
            from importlib import metadata as m
            for d in PIPNAMES:
                try: r['version'] = m.version(d); break
                except m.PackageNotFoundError: pass
        except ImportError: pass
    sys.stdout.write(json.dumps(r))
"""


def run(cmd, timeout=15):
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    try:
        out, _ = p.communicate(timeout=timeout)
        return p.returncode, out.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        p.kill()
        p.communicate()
        return None, ""


def probe(exe, name=""):
    names = [PIP_NAME.get(name, name), name, name.split(".")[0], name.replace("_", "-")]
    src = PROBE.replace("PIPNAMES", repr(names)) + "\nmain(%r)\n" % name
    try:
        code, out = run([exe, "-c", src])
        return json.loads(out[out.index("{"):]) if code == 0 else None
    except (OSError, ValueError):
        return None


def is_store_stub(p):
    """Windows の「Microsoft Store を開くだけ」の偽の python.exe"""
    try:
        return WIN and "windowsapps" in p.lower() and os.path.getsize(p) == 0
    except OSError:
        return WIN and "windowsapps" in p.lower()


def on_path(names):
    """PATH の順に、見つかった実行ファイルをすべて返す"""
    out, seen = [], set()
    exts = [".exe", ".bat", ".cmd"] if WIN else [""]
    for d in os.environ.get("PATH", "").split(os.pathsep):
        for n in names:
            for e in exts:
                p = os.path.join(d.strip('"'), n + e)
                k = os.path.normcase(os.path.abspath(p))
                if d and k not in seen and os.path.isfile(p) and os.access(p, os.X_OK):
                    seen.add(k)
                    out.append(os.path.abspath(p))
    return out


def candidates():
    h, cwd = os.path.expanduser("~"), os.getcwd()
    out = [sys.executable] + on_path(["python", "python3"] + ["python3.%d" % i for i in range(6, 20)])
    if WIN:
        L = os.environ.get("LOCALAPPDATA", ""), os.environ.get("ProgramFiles", ""), os.environ.get("ProgramFiles(x86)", "")
        pats = [os.path.join(L[0], "Programs", "Python", "Python*", "python.exe"), os.path.join(L[1], "Python*", "python.exe"), os.path.join(L[2], "Python*", "python.exe"), "C:\\Python*\\python.exe",
                os.path.join(h, "anaconda3", "python.exe"), os.path.join(h, "miniconda3", "python.exe"), os.path.join(h, ".pyenv", "pyenv-win", "versions", "*", "python.exe")]
        venv = ("Scripts", "python.exe")
        try:
            out += re.findall(r"([A-Za-z]:\\[^\r\n]*python[\w.]*\.exe)", run(["py", "-0p"])[1])
        except OSError:
            pass
    else:
        pats = ["/usr/bin/python3*", "/usr/local/bin/python3*", "/opt/homebrew/bin/python3*", "/opt/*/bin/python3*", h + "/.pyenv/versions/*/bin/python3", h + "/anaconda3/bin/python", h + "/miniconda3/bin/python",
                h + "/.local/share/uv/python/*/bin/python3", "/Library/Frameworks/Python.framework/Versions/3.*/bin/python3"]
        venv = ("bin", "python")
    for p in pats:
        out += [x for x in sorted(glob.glob(p)) if WIN or re.search(r"python(3(\.\d+)?)?$", x)]
    d = cwd
    for _ in range(3):                               # 今のフォルダと、その上にある仮想環境
        for n in ("venv", ".venv", "env"):
            out.append(os.path.join(d, n, *venv))
        d = os.path.dirname(d)
    return [p for p in out if os.path.isfile(p)]


def pip_owner(p):
    """pip コマンドが、どの Python のものか"""
    try:
        m = re.search(r"\(python (\S+)\)", run([p, "--version"])[1])
        loc = re.search(r"from (.+?)[\\/]pip\b", run([p, "--version"])[1])
        return (m.group(1) if m else "?"), (loc.group(1) if loc else "")
    except OSError:
        return "?", ""


def quote(p):
    return '"%s"' % p if " " in p else p


def shadow(name):
    """import を横取りする、同じ名前の自作ファイル"""
    top = name.split(".")[0]
    for p in (top + ".py", os.path.join(top, "__init__.py")):
        if os.path.isfile(p):
            return os.path.abspath(p)
    return None


def collect(name):
    seen, out, stub = {}, [], []
    for p in candidates():
        if is_store_stub(p):
            stub.append(p)
            continue
        r = probe(p, name)
        if not r:
            continue
        k = os.path.normcase(os.path.realpath(r["prefix"])) + r["ver"]
        if k in seen:
            continue
        seen[k] = r
        r["path"] = p
        out.append(r)
    return out, stub


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pydoko", description="どの Python に何が入っているかを調べます")
    ap.add_argument("module", nargs="?", default="", help="調べるモジュール（import に書く名前）")
    ap.add_argument("--json", action="store_true", help="結果を JSON で出す")
    ap.add_argument("--no-color", action="store_true")
    ap.add_argument("--version", action="version", version="pydoko " + __version__)
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    if WIN:
        os.system("")
    name = a.module.strip()
    if name and not re.match(r"^[^\W\d]\w*([.\-]\w+)*$", name):
        print("pydoko: モジュール名として読めません: " + name, file=sys.stderr)
        return 2
    back = {v.lower(): k for k, v in PIP_NAME.items() if k != "win32com" and k != "win32gui"}
    asked = name
    if name.lower() in back:                          # pip の名前で聞かれたとき
        name = back[name.lower()]
    elif "-" in name:
        name = name.replace("-", "_")
    pys, stub = collect(name)
    me = pys[0] if pys else None
    if not me:
        print("pydoko: この Python を調べられませんでした", file=sys.stderr)
        return 2
    first = next(iter(on_path(["python"])), None) or next(iter(on_path(["python3"])), None)
    pips = []
    for p in on_path(["pip", "pip3"])[:8]:           # 同じ入れ先のものはまとめる
        v, s = pip_owner(p)
        if (v, s) not in [x[1:] for x in pips]:
            pips.append((p, v, s))
    if a.json:
        print(json.dumps({"module": name, "pythons": pys, "pips": [{"path": p, "python": v, "site": s} for p, v, s in pips], "shadow": name and shadow(name)}, ensure_ascii=False, indent=2))
        return 0 if not name or me["found"] else 1
    color = (sys.stdout.isatty() and not a.no_color and not os.environ.get("NO_COLOR")) or bool(os.environ.get("FORCE_COLOR"))
    c = lambda s, k: "\033[%sm%s\033[0m" % (k, s) if color else s
    tag = lambda r: "%s%s%s" % (r["ver"], "" if r["bits"] == 64 else "（32bit）", "  仮想環境" if r["venv"] else "")

    print(c("今この画面で動いている Python", "1"))
    print("  %s  %s\n" % (me["path"], tag(me)))
    warns = []
    if first and is_store_stub(first):
        warns.append("「python」と打つと Microsoft Store が開きます。設定の「アプリ実行エイリアス」で python.exe をオフにするか、py コマンドを使ってください。")
    if pips and not name:
        print(c("pip コマンドの入れ先", "1"))
        for p, v, s in pips:
            print("  %s\n      → Python %s  %s" % (p, v, s))
        print("")
    if pips and os.path.normcase(os.path.realpath(pips[0][2] or me["site"])) not in [os.path.normcase(os.path.realpath(x)) for x in (me["site"], me["user"]) if x]:
        warns.append("「pip install」は、今の Python とは別の Python（%s）に入れます。python -m pip install の形で使うと、必ず今の Python に入ります。" % pips[0][1])

    print(c("見つかった Python と、%s の有無" % asked if name else "見つかった Python", "1"))
    for r in pys:
        mark = ""
        if name:
            mark = c("[ある]", "32") + " " if r["found"] else c("[ない]", "31") + " "
        print("  %s%s  %s%s%s" % (mark, r["path"], tag(r), c("  ← 今の Python", "36") if r is me else "", "" if r["pip"] else "  pip なし"))
        if name and r["found"]:
            print("         %s%s" % (r["found"], "（%s）" % r["version"] if r["version"] else ""))
    print("")
    code = 0
    if name:
        sh, pip_name = shadow(name), PIP_NAME.get(name, name)
        have = [r for r in pys if r["found"]]
        if sh:
            warns.insert(0, "今のフォルダに同じ名前のファイルがあります: %s\n    本物の代わりにこちらが読み込まれます。別の名前に変え、__pycache__ も消してください。" % sh)
        if me["found"]:
            print(c("今の Python には入っています。", "32"))
            if not sh:
                print("それでもエラーになるときは、エディタやバッチが別の Python を使っています。次の Python を指定してください。\n  " + me["path"])
        else:
            code = 1
            print(c("今の Python には入っていません。", "31"))
            if name in REMOVED:
                print("%s は Python %s で標準ライブラリから外されました。%s" % (name, REMOVED[name], "legacy-cgi を入れると補えます。" if name in ("cgi", "cgitb") else "別の書き方に直す必要があります。"))
                pip_name = "legacy-cgi" if name in ("cgi", "cgitb") else None
            elif me["builtin"]:
                print("標準ライブラリのはずですが、見つかりません。OS の追加パッケージ（python3-tk など）が必要な可能性があります。")
                pip_name = None
            if pip_name:
                if me["managed"] and not me["venv"]:
                    print("この Python は OS が管理しているため、仮想環境を作って入れます。")
                    print(c("  %s -m venv venv" % quote(me["path"]), "1"))
                    print(c("  %s -m pip install %s" % (os.path.join("venv", "bin", "python"), pip_name), "1"))
                else:
                    print("次のコマンドで、今の Python に入ります。")
                    if not me["pip"]:
                        print(c("  %s -m ensurepip" % quote(me["path"]), "1"))
                    print(c("  %s -m pip install %s" % (quote(me["path"]), pip_name), "1"))
                if pip_name.lower() != name.lower() and pip_name != "legacy-cgi":
                    print("（import するときの名前は %s、pip での名前は %s です）" % (name, pip_name))
            if have:
                print("すでに入っている Python で動かすこともできます。\n" + c("  %s スクリプト名.py" % quote(have[0]["path"]), "1"))
        print("")
    for w in warns:
        print("%s %s" % (c("[注意]", "33"), w))
    if not name and not warns:
        print("python と pip の向き先はそろっています。")
    return code


if __name__ == "__main__":
    sys.exit(main())
