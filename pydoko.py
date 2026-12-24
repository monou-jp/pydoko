#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pydoko - 「pip install したのに ModuleNotFoundError」の原因を調べるツール

使い方:
    python pydoko.py                 使われている Python・pip と、入っている Python の一覧を出す
    python pydoko.py requests        requests がどの Python に入っているか、どう入れればよいかを出す
    python pydoko.py cv2 numpy       いくつかまとめて調べる
    python pydoko.py --help          すべての指定を見る

追加のライブラリは不要です。このファイル1つで動きます。
"""
import os
import sys

if __name__ == "__main__":
    # 今のフォルダやこのファイルの隣にある自作ファイル（json.py など）に、標準ライブラリを横取りされないようにする
    _here = {os.path.normcase(os.path.abspath(p or ".")) for p in ("", os.getcwd(), os.path.dirname(os.path.abspath(__file__)))}
    sys.path[:] = [p for p in sys.path if os.path.normcase(os.path.abspath(p or ".")) not in _here]

import argparse
import glob
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor

__version__ = "1.1.0"
WIN = os.name == "nt"
NAME_RE = re.compile(r"^[^\W\d]\w*([.\-]\w+)*$")
TIMEOUT = 30

# import に書く名前 -> pip で入れるときの名前（よく間違えるもの）
PIP_NAME = {
    "PIL": "Pillow", "yaml": "PyYAML", "bs4": "beautifulsoup4", "cv2": "opencv-python", "dotenv": "python-dotenv",
    "MySQLdb": "mysqlclient", "sklearn": "scikit-learn", "skimage": "scikit-image", "docx": "python-docx",
    "pptx": "python-pptx", "dateutil": "python-dateutil", "jwt": "PyJWT", "Crypto": "pycryptodome",
    "Cryptodome": "pycryptodomex", "fitz": "PyMuPDF", "serial": "pyserial", "win32api": "pywin32",
    "win32com": "pywin32", "win32gui": "pywin32", "win32con": "pywin32", "pythoncom": "pywin32",
    "pywintypes": "pywin32", "magic": "python-magic", "usb": "pyusb", "OpenSSL": "pyOpenSSL",
    "google.generativeai": "google-generativeai", "google.genai": "google-genai", "google.protobuf": "protobuf",
    "googleapiclient": "google-api-python-client", "attr": "attrs", "git": "GitPython",
    "psycopg2": "psycopg2-binary", "wx": "wxPython", "zmq": "pyzmq", "Xlib": "python-xlib", "ldap": "python-ldap",
    "pkg_resources": "setuptools", "websocket": "websocket-client", "socks": "PySocks", "nacl": "PyNaCl",
    "jose": "python-jose", "multipart": "python-multipart", "slugify": "python-slugify", "Bio": "biopython",
    "gi": "PyGObject", "OpenGL": "PyOpenGL", "dns": "dnspython", "speech_recognition": "SpeechRecognition",
    "telegram": "python-telegram-bot", "discord": "discord.py", "MeCab": "mecab-python3", "pdfminer": "pdfminer.six",
    "ffmpeg": "ffmpeg-python", "whisper": "openai-whisper", "faiss": "faiss-cpu", "mpl_toolkits": "matplotlib",
}
# pip の名前から import 名を逆に引くとき、使わないもの（同じ pip パッケージに複数の import 名があるなど）
NO_BACK = {"win32com", "win32gui", "win32con", "pythoncom", "pywintypes", "pkg_resources", "mpl_toolkits"}

# 標準ライブラリから外されたもの: 名前 -> (外された版, 代わりに入れられる pip パッケージ)
REMOVED = {
    "distutils": ("3.12", "setuptools"), "imp": ("3.12", None), "asyncore": ("3.12", "pyasyncore"),
    "asynchat": ("3.12", "pyasynchat"), "smtpd": ("3.12", "standard-smtpd"),
    "cgi": ("3.13", "legacy-cgi"), "cgitb": ("3.13", "legacy-cgi"), "audioop": ("3.13", "audioop-lts"),
    "aifc": ("3.13", "standard-aifc"), "chunk": ("3.13", "standard-chunk"), "crypt": ("3.13", "standard-crypt"),
    "imghdr": ("3.13", "standard-imghdr"), "mailcap": ("3.13", "standard-mailcap"),
    "nntplib": ("3.13", "standard-nntplib"), "pipes": ("3.13", "standard-pipes"), "sndhdr": ("3.13", "standard-sndhdr"),
    "sunau": ("3.13", "standard-sunau"), "telnetlib": ("3.13", "standard-telnetlib"), "uu": ("3.13", "standard-uu"),
    "xdrlib": ("3.13", "standard-xdrlib"), "msilib": ("3.13", None), "nis": ("3.13", None),
    "ossaudiodev": ("3.13", None), "spwd": ("3.13", None), "lib2to3": ("3.13", None),
}

# 見つけた Python それぞれの中で動かすコード。標準入力から渡す。
# 調べる対象のライブラリを import はしない（場所を探すだけなので、ライブラリのコードは動かない）。
PROBE = r"""
import sys, os
sys.path[:] = [p for p in sys.path if p not in ('', '.', os.getcwd())]
import json
def tops(m, d):
    try:
        dist = m.distribution(d)
        t = (dist.read_text('top_level.txt') or '').split()
        if not t:
            for f in dist.files or []:
                p = str(f).replace('\\', '/').split('/')
                if p[0].endswith(('.dist-info', '.egg-info', '.data')) or p[0] in ('..', '__pycache__'):
                    continue
                n = p[0][:-3] if len(p) == 1 and p[0].endswith('.py') else (p[0] if len(p) > 1 else '')
                if n and n not in t:
                    t.append(n)
        return t
    except Exception:
        return []
def where(u, PathFinder, name):
    parts = name.split('.')
    s = u.find_spec(parts[0])
    for i in range(1, len(parts)):
        if s is None or not s.submodule_search_locations:
            return None
        s = PathFinder.find_spec('.'.join(parts[:i + 1]), list(s.submodule_search_locations))
    if s is None:
        return None
    if s.origin and s.origin != 'namespace':
        return s.origin
    return (list(s.submodule_search_locations or []) or ['namespace'])[0]
def info(mods):
    import sysconfig, site
    import importlib.util as u
    from importlib.machinery import PathFinder
    paths = sysconfig.get_paths()
    r = {'exe': sys.executable, 'ver': '%d.%d.%d' % sys.version_info[:3],
         'venv': sys.prefix != getattr(sys, 'base_prefix', sys.prefix), 'bits': 64 if sys.maxsize > 2 ** 32 else 32,
         'prefix': sys.prefix, 'base': getattr(sys, 'base_prefix', sys.prefix), 'site': paths['purelib'],
         'user': (site.ENABLE_USER_SITE and site.getusersitepackages()) or '',
         'managed': os.path.exists(os.path.join(paths['stdlib'], 'EXTERNALLY-MANAGED')),
         'conda': os.path.isdir(os.path.join(sys.prefix, 'conda-meta')), 'mods': {}}
    try:
        r['pip'] = u.find_spec('pip') is not None
    except Exception:
        r['pip'] = False
    try:
        from importlib import metadata as m
    except ImportError:
        m = None
    for name, cands, bydist in mods:
        top = name.split('.')[0]
        x = {'found': None, 'version': '', 'dist': '', 'as': '', 'broken': False,
             'builtin': top in sys.builtin_module_names or top in getattr(sys, 'stdlib_module_names', ())}
        try:
            x['found'] = where(u, PathFinder, name)
        except Exception as e:
            x['error'] = str(e)
        if m is not None:
            for d in cands:
                try:
                    x['version'] = m.version(d)
                    x['dist'] = d
                    break
                except Exception:
                    pass
            if x['found'] and not x['dist'] and not x['builtin']:
                try:
                    for d in m.packages_distributions().get(top, []):
                        x['version'], x['dist'] = m.version(d), d
                        break
                except Exception:
                    pass
            if not x['found'] and x['dist']:
                for t in (tops(m, x['dist']) if bydist else []):
                    try:
                        f = where(u, PathFinder, t)
                    except Exception:
                        f = None
                    if f:
                        x['found'], x['as'] = f, t
                        break
                else:
                    x['broken'] = True
        r['mods'][name] = x
    sys.stdout.write('\nPYDOKO:' + json.dumps(r))
"""


# ---------------------------------------------------------------- 外部コマンド

def run(cmd, data=None, timeout=TIMEOUT):
    """コマンドを実行して (終了コード, 標準出力) を返す。起動できないときは OSError"""
    kw = {"creationflags": 0x08000000} if WIN else {}       # Windows で黒い画面を出さない
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE if data is not None else subprocess.DEVNULL,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, **kw)
    try:
        out, _ = p.communicate(data, timeout=timeout)
    except subprocess.TimeoutExpired:
        p.kill()
        p.communicate()
        return None, ""
    return p.returncode, out.decode("utf-8", "replace")


def probe(exe, mods=()):
    """Python を1つ起動して、場所・版・ライブラリの有無を調べる。調べられなければ None

    コードはコマンドラインではなく標準入力で渡す（.bat の Python でも安全に動かすため）。
    """
    src = PROBE + "\ninfo(%r)\n" % [list(m) for m in mods]
    try:
        code, out = run([exe, "-"], data=src.encode("utf-8"))
        if code != 0:
            return None
        r = json.loads(out[out.rindex("PYDOKO:") + 7:])
    except (OSError, ValueError):
        return None
    r["path"] = exe
    return r


# ---------------------------------------------------------------- Python を探す

def key(p):
    return os.path.normcase(os.path.abspath(p))


def realkey(p):
    try:
        return os.path.normcase(os.path.realpath(p))
    except (OSError, ValueError):
        return key(p)


def is_exe(p):
    return os.path.isfile(p) and os.access(p, os.X_OK)


def on_path(names):
    """PATH の順に、見つかった実行ファイルをすべて返す（相対パスの PATH は使わない）"""
    out, seen = [], set()
    exts = [".exe", ".bat", ".cmd"] if WIN else [""]
    for d in os.environ.get("PATH", "").split(os.pathsep):
        d = d.strip().strip('"')
        if not d or not os.path.isabs(d):
            continue
        for n in names:
            for e in exts:
                p = os.path.join(d, n + e)
                if key(p) not in seen and is_exe(p):
                    seen.add(key(p))
                    out.append(os.path.abspath(p))
    return out


def in_windowsapps(p):
    return WIN and "\\windowsapps\\" in p.lower()


def py_launcher():
    """Windows の py ランチャーが知っている Python と、py で起動される Python"""
    exe = next(iter(on_path(["py"])), None)
    if not exe:
        return [], None
    try:
        out = run([exe, "-0p"])[1]
    except OSError:
        return [], None
    found, default = [], None
    for line in out.splitlines():
        m = re.search(r"([A-Za-z]:\\.*?python[\w.]*\.exe)", line)
        if m:
            found.append(m.group(1))
            if "*" in line[:m.start()]:
                default = m.group(1)
    return found, default


def local_venvs():
    """今のフォルダと、その上2つのフォルダにある仮想環境"""
    bindir, exe = ("Scripts", "python.exe") if WIN else ("bin", "python")
    out, d = [], os.getcwd()
    for _ in range(3):
        for n in ("venv", ".venv", "env"):
            if os.path.isfile(os.path.join(d, n, "pyvenv.cfg")):
                out.append(os.path.join(d, n, bindir, exe))
        d = os.path.dirname(d)
    return out


def candidates(local=True):
    """パソコンの中の Python らしいものを、すべて集める"""
    h = os.path.expanduser("~")
    out = on_path(["python", "python3"] + ["python3.%d" % i for i in range(6, 20)])
    envs = [os.environ.get("VIRTUAL_ENV", ""), os.environ.get("CONDA_PREFIX", "")]
    conda = ("anaconda3", "miniconda3", "miniforge3", "mambaforge")
    py_default = None
    if WIN:
        L, P, P86, PD, AD = [os.environ.get(k, "") for k in ("LOCALAPPDATA", "ProgramFiles", "ProgramFiles(x86)", "ProgramData", "APPDATA")]
        pats = [(L, "Programs", "Python", "Python*", "python.exe"), (L, "Python", "*", "python.exe"),
                (P, "Python*", "python.exe"), (P86, "Python*", "python.exe"), ("C:\\", "Python*", "python.exe"),
                (h, ".pyenv", "pyenv-win", "versions", "*", "python.exe"), (AD, "uv", "python", "*", "python.exe")]
        for base in (h, PD, L):
            for c in conda:
                pats += [(base, c, "python.exe"), (base, c, "envs", "*", "python.exe")]
        pats = [os.path.join(*p) for p in pats if p[0]]
        for e in envs:
            if e:
                out += [os.path.join(e, "python.exe"), os.path.join(e, "Scripts", "python.exe")]
        found, py_default = py_launcher()
        out += found
    else:
        pats = ["/usr/bin/python3*", "/usr/local/bin/python3*", "/opt/homebrew/bin/python3*", "/opt/local/bin/python3*",
                "/opt/*/bin/python3*", "/Library/Frameworks/Python.framework/Versions/3.*/bin/python3",
                h + "/.pyenv/versions/*/bin/python3", h + "/.local/bin/python3*", h + "/.local/share/uv/python/*/bin/python3",
                h + "/.asdf/installs/python/*/bin/python3", h + "/.local/share/mise/installs/python/*/bin/python3"]
        for c in conda:
            pats += [h + "/" + c + "/bin/python", h + "/" + c + "/envs/*/bin/python", "/opt/" + c + "/bin/python"]
        for e in envs:
            if e:
                out.append(os.path.join(e, "bin", "python"))
    for p in pats:
        out += [x for x in sorted(glob.glob(p)) if WIN or re.search(r"python(3(\.\d+)?)?$", x)]
    if local:
        out += local_venvs()
    res, seen = [], set()
    for p in out:
        if key(p) not in seen and os.path.isfile(p):
            seen.add(key(p))
            res.append(os.path.abspath(p))
    return res, py_default


# ---------------------------------------------------------------- pip を調べる

def script_python(p):
    """pip などのコマンドが使う Python を、ファイルに書かれた #! から読む（pip を実行しない）"""
    try:
        with open(p, "rb") as f:
            data = f.read(4 << 20)
    except OSError:
        return None
    line = None
    if data.startswith(b"#!"):
        line = data[2:].split(b"\n", 1)[0]
        if line.strip() == b"/bin/sh":                    # 長いパスのときの書き方
            m = re.search(br"^'''exec' (\"[^\"]+\"|\S+)", data, re.M)
            line = m.group(1) if m else None
    elif WIN:                                              # pip.exe は、末尾に #! と zip がついている
        m = re.search(br"#!((?:(?!#!)[^\r\n])+)[\r\n]+PK\x03\x04", data)
        line = m.group(1) if m else None
    if not line:
        return None
    line = line.decode("utf-8", "replace").strip()
    if line.startswith('"'):
        exe = line[1:].split('"', 1)[0]
    elif WIN and line.lower().endswith(".exe"):          # 引用符なしの、空白を含む Windows のパス
        exe = line
    else:
        parts = line.split()
        exe = parts[0] if parts else ""
        if os.path.basename(exe) == "env":
            rest = [x for x in parts[1:] if not x.startswith("-") and "=" not in x]
            exe = next(iter(on_path(rest[:1])), "") if rest else ""
    if WIN and exe and not os.path.isabs(exe) and not exe.startswith(("/", "\\")):
        exe = os.path.join(os.path.dirname(p), exe)
    return exe or None


def pip_info(p):
    """pip コマンド1つについて、どの Python に入れるのか"""
    exe = script_python(p)
    if exe:
        return {"path": p, "python": exe, "ok": os.path.isfile(exe), "ver": "", "site": ""}
    try:                                                   # 読めなければ、pip --version で調べる
        code, out = run([p, "--version"])
    except OSError:
        code, out = None, ""
    m = re.search(r"from (.+?)[\\/]pip[\\/]? \(python (\S+)\)", out)
    return {"path": p, "python": None, "ok": code == 0 and bool(m), "ver": m.group(2) if m else "", "site": m.group(1) if m else ""}


# ---------------------------------------------------------------- 調べる

def shadow(name):
    """import を横取りする、今のフォルダにある同じ名前の自作ファイル"""
    top = name.split(".")[0]
    for p in [top + ".py", os.path.join(top, "__init__.py"), top + ".pyc", top + ".pyd", top + ".so"] + \
            sorted(glob.glob(top + ".*.pyd") + glob.glob(top + ".*.so")):
        if os.path.isfile(p):
            return os.path.abspath(p)
    return None


def pip_key(n):
    return re.sub(r"[-_.]+", "-", n).lower()


def resolve_name(asked):
    """調べる名前を import の名前にそろえる。(import 名, pip の名前として聞かれたか)"""
    back = {}
    for k, v in PIP_NAME.items():
        if k not in NO_BACK:
            back.setdefault(pip_key(v), k)
    if pip_key(asked) in back and asked not in PIP_NAME:
        return back[pip_key(asked)], True
    if "-" in asked:
        return asked.replace("-", "_"), True
    return asked, False


def vtuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v)[:2])


def quote(p):
    return '"%s"' % p if (" " in p or "(" in p) else p


def analyze(asked_list, python=None, local=True):
    """すべてを調べて、結果を dict で返す（表示と JSON はこの結果から作る）"""
    mods = []
    for asked in asked_list:
        name, bydist = resolve_name(asked)
        cands = [PIP_NAME.get(name, name), name, asked, name.split(".")[0], name.replace("_", "-")]
        cands = [c for i, c in enumerate(cands) if c not in cands[:i]]
        mods.append({"asked": asked, "name": name, "bydist": bydist, "cands": cands})
    pm = [(m["name"], m["cands"], m["bydist"]) for m in mods]

    paths, py_default = candidates(local)
    first = python or sys.executable
    paths = [first] + [p for p in paths if key(p) != key(first)]
    workers = max(1, min(8, len(paths)))
    with ThreadPoolExecutor(max_workers=workers) as ex:
        results = list(ex.map(lambda p: probe(p, pm), paths))

    pys, bypath, seen, stubs, failed = [], {}, {}, [], []

    def add(p, r):
        k = (realkey(r["prefix"]), r["ver"])
        if k in seen:
            r = seen[k]
        else:
            seen[k] = r
            pys.append(r)
        bypath[key(p)] = r
        bypath.setdefault(key(r["exe"]), r)
        return r

    for p, r in zip(paths, results):
        if r:
            add(p, r)
        elif in_windowsapps(p):
            stubs.append(p)
        elif p != first:
            failed.append(p)
    bad = set(key(p) for p in stubs + failed)
    me = bypath.get(key(first))
    if not me:
        return None

    def lookup(exe):
        if not exe:
            return None
        if key(exe) in bypath:
            return bypath[key(exe)]
        if key(exe) in bad or not os.path.isfile(exe):
            return None
        r = probe(exe, pm)                               # pip の Python が一覧になければ、追加で調べる
        return add(exe, r) if r else None

    # コマンドの向き先
    cmds = []
    for n in ["python", "python3"] + (["py"] if WIN else []):
        if n == "py":
            if py_default:
                cmds.append({"cmd": "py", "path": next(iter(on_path(["py"])), "py"), "python": lookup(py_default)})
            continue
        p = next(iter(on_path([n])), None)
        if p:
            cmds.append({"cmd": n, "path": p, "python": None if p in stubs else lookup(p), "stub": p in stubs})
    pips, firstpip = [], {}
    for p in on_path(["pip", "pip3"])[:10]:
        i = pip_info(p)
        rec = lookup(i["python"]) if i["python"] else None
        if rec is None and i["site"]:
            rec = next((r for r in pys if realkey(i["site"]) in [realkey(x) for x in (r["site"], r["user"]) if x]), None)
        i["rec"] = rec
        pips.append(i)
        n = os.path.splitext(os.path.basename(p))[0].lower()
        firstpip.setdefault(n, i)
    for n in ("pip", "pip3"):
        if n in firstpip:
            i = firstpip[n]
            cmds.append({"cmd": n, "path": i["path"], "python": i["rec"], "ok": i["ok"], "target": i["python"] or ""})

    # 注意
    warns = []
    pycmd = next((c for c in cmds if c["cmd"] == "python"), None) or next((c for c in cmds if c["cmd"] == "python3"), None)
    if pycmd and pycmd.get("stub"):
        warns.append("「python」と打つと Microsoft Store が開きます。設定の「アプリ実行エイリアス」で python.exe をオフにするか、py コマンドを使ってください。")
    elif pycmd and pycmd["python"] and pycmd["python"] is not me:
        warns.append("コマンドで「%s」と打つと、今とは別の Python（%s  %s）が動きます。エディタとコマンドで使う Python をそろえてください。"
                     % (pycmd["cmd"], pycmd["python"]["path"], pycmd["python"]["ver"]))
    pipcmd = firstpip.get("pip") or firstpip.get("pip3")
    if pipcmd:
        pn = os.path.splitext(os.path.basename(pipcmd["path"]))[0]
        if not pipcmd["ok"]:
            warns.append("「%s」コマンドは使えません（%s の Python が見つかりません）。Python を消したあとに残ったものです。python -m pip の形で使ってください。"
                         % (pn, pipcmd["path"]))
        elif pipcmd["rec"] is not None and pipcmd["rec"] is not me:
            warns.append("「%s install」は、今の Python とは別の Python（%s  %s）に入れます。python -m pip install の形で使うと、必ず今の Python に入ります。"
                         % (pn, pipcmd["rec"]["path"], pipcmd["rec"]["ver"]))
    if os.environ.get("PYTHONHOME"):
        warns.append("環境変数 PYTHONHOME が設定されています（%s）。別の Python が正しく動かなくなる原因になります。特に理由がなければ消してください。" % os.environ["PYTHONHOME"])
    if os.environ.get("PYTHONPATH"):
        warns.append("環境変数 PYTHONPATH が設定されています（%s）。ここにあるライブラリは、どの Python からも読み込まれます。" % os.environ["PYTHONPATH"])
    ve = os.environ.get("VIRTUAL_ENV")
    if ve and realkey(ve) != realkey(me["prefix"]):
        warns.append("仮想環境（%s）を有効にしていますが、今の Python はその仮想環境のものではありません。" % ve)

    # ライブラリごとの結果
    for m in mods:
        name = m["name"]
        x = me["mods"].get(name, {})
        m["found"] = x.get("found")
        m["version"] = x.get("version", "")
        m["import_as"] = x.get("as") or ""
        m["broken"] = bool(x.get("broken"))
        m["shadow"] = shadow(m["import_as"] or name)
        m["have"] = [r["path"] for r in pys if r["mods"].get(name, {}).get("found")]
        dist = next((r["mods"][name]["dist"] for r in pys if r["mods"].get(name, {}).get("found") and r["mods"][name].get("dist")), "")
        pip_name = PIP_NAME.get(name) or dist or (m["asked"] if m["bydist"] else name)
        m["pip_name"] = pip_name
        m["note"], m["commands"] = "", []
        if m["found"]:
            continue
        top = name.split(".")[0]
        if top in REMOVED and vtuple(me["ver"]) >= vtuple(REMOVED[top][0]):
            ver, rep = REMOVED[top]
            m["note"] = "%s は Python %s で標準ライブラリから外されました。" % (top, ver) + \
                ("%s を入れると補えます。" % rep if rep else "別の書き方に直す必要があります。")
            pip_name = rep
        elif x.get("builtin"):
            m["note"] = "標準ライブラリのはずですが、見つかりません。OS の追加パッケージ（%s など）が必要な可能性があります。" % (
                "python3-tk" if top == "tkinter" else "python3-%s" % top)
            pip_name = None
        elif m["broken"]:
            m["note"] = "pip には %s が登録されていますが、本体が見つかりません。入れ直すと直る可能性があります。" % x.get("dist")
        m["pip_name"] = pip_name
        if not pip_name:
            continue
        exe = quote(me["path"])
        if me["managed"] and not me["venv"]:
            vpy = os.path.join("venv", "Scripts", "python.exe") if WIN else os.path.join("venv", "bin", "python")
            m["venv_needed"] = True
            m["commands"] = ["%s -m venv venv" % exe, "%s -m pip install %s" % (vpy, pip_name)]
        else:
            m["commands"] = (["%s -m ensurepip" % exe] if not me["pip"] else []) + \
                            ["%s -m pip install %s%s" % (exe, "--force-reinstall " if m["broken"] else "", pip_name)]
    return {"pydoko": __version__, "me": me, "pythons": pys, "commands": cmds, "pips": pips, "modules": mods,
            "warnings": warns, "stubs": stubs, "failed": failed}


# ---------------------------------------------------------------- 表示

def enable_vt():
    """Windows の端末で色を出せるようにする"""
    try:
        import ctypes
        k = ctypes.windll.kernel32
        h, mode = k.GetStdHandle(-11), ctypes.c_uint32()
        if k.GetConsoleMode(h, ctypes.byref(mode)):
            k.SetConsoleMode(h, mode.value | 4)
    except Exception:
        pass


def to_json(rep):
    def py(r):
        d = {k: v for k, v in r.items() if k != "mods"}
        d["modules"] = r["mods"]
        if rep["modules"]:                              # 1.0 との互換: 最初のライブラリの結果
            f = r["mods"].get(rep["modules"][0]["name"], {})
            d.update(found=f.get("found"), version=f.get("version", ""), builtin=f.get("builtin", False))
        return d
    mods = [{k: m.get(k) for k in ("asked", "name", "import_as", "pip_name", "found", "version", "broken", "shadow", "have", "note", "commands")}
            for m in rep["modules"]]
    return {
        "pydoko": rep["pydoko"],
        "current": rep["me"]["path"],
        "module": rep["modules"][0]["name"] if rep["modules"] else "",
        "shadow": rep["modules"][0]["shadow"] if rep["modules"] else None,
        "modules": mods,
        "pythons": [py(r) for r in rep["pythons"]],
        "commands": [{"command": c["cmd"], "path": c["path"], "python": c["python"]["path"] if c.get("python") else None,
                      "store_stub": bool(c.get("stub"))} for c in rep["commands"]],
        "pips": [{"path": i["path"], "python": i["rec"]["ver"] if i["rec"] else i["ver"] or "?", "python_path": i["python"] or (i["rec"] or {}).get("path"),
                  "site": (i["rec"] or {}).get("site") or i["site"], "ok": i["ok"]} for i in rep["pips"]],
        "warnings": rep["warnings"],
        "not_runnable": rep["failed"],
    }


def render(rep, color):
    c = lambda s, k: "\033[%sm%s\033[0m" % (k, s) if color else s
    me = rep["me"]

    def tag(r):
        return "%s%s%s%s" % (r["ver"], "" if r["bits"] == 64 else "（32bit）", "  仮想環境" if r["venv"] else "", "  conda" if r.get("conda") else "")

    print(c("今この画面で動いている Python", "1"))
    print("  %s  %s\n" % (me["path"], tag(me)))
    if not rep["modules"]:
        if rep["commands"]:
            print(c("コマンドの向き先", "1"))
            w = max(len(x["cmd"]) for x in rep["commands"])
            for x in rep["commands"]:
                r = x.get("python")
                if x.get("stub"):
                    dest = c("Microsoft Store を開くだけのもの", "33")
                elif r:
                    dest = "%s  %s%s" % (r["path"], r["ver"], c("  ← 今の Python", "36") if r is me else "")
                elif x["cmd"].startswith("pip") and not x.get("ok", True):
                    dest = c("使えません（%s がありません）" % (x.get("target") or "Python"), "31")
                else:
                    dest = "?"
                print("  %s  → %s" % (x["cmd"].ljust(w), dest))
                if x["cmd"].startswith("pip"):
                    print("  %s    %s" % (" " * w, c(x["path"], "2")))
            print("")
        groups = []                                    # 同じフォルダで同じ入れ先の pip / pip3 はまとめる
        for i in rep["pips"]:
            g = next((g for g in groups if os.path.dirname(g[0]["path"]) == os.path.dirname(i["path"]) and g[0]["python"] == i["python"]
                      and g[0]["rec"] is i["rec"]), None)
            if g:
                g.append(i)
            else:
                groups.append([i])
        if len(groups) > 1:
            print(c("PATH にある pip と、その入れ先", "1"))
            for g in groups:
                i, r = g[0], g[0]["rec"]
                other = [os.path.splitext(os.path.basename(x["path"]))[0] for x in g[1:]]
                if r:
                    dest = "Python %s  %s" % (r["ver"], r["path"])
                elif not i["ok"]:
                    dest = c("使えません（%s がありません）" % (i["python"] or "Python"), "31")
                else:
                    dest = "Python %s  %s" % (i["ver"] or "?", i["site"])
                print("  %s%s\n      → %s" % (i["path"], c("（%s も同じ）" % "、".join(other), "2") if other else "", dest))
            print("")

    names = [m["name"] for m in rep["modules"]]
    for m in rep["modules"] or [None]:
        title = "見つかった Python と、%s の有無" % m["asked"] if m else "見つかった Python"
        print(c(title, "1"))
        for r in rep["pythons"]:
            x = r["mods"].get(m["name"], {}) if m else {}
            mark = ""
            if m:
                mark = c("[ある]", "32") + " " if x.get("found") else c("[ない]", "31") + " "
            print("  %s%s  %s%s%s" % (mark, r["path"], tag(r), c("  ← 今の Python", "36") if r is me else "", "" if r["pip"] else "  pip なし"))
            if m and x.get("found"):
                print("         %s%s" % (x["found"], "（%s）" % x["version"] if x.get("version") else ""))
        print("")
        if not m:
            break
        if m["found"]:
            print(c("今の Python には入っています。", "32"))
            if m["import_as"]:
                print("import するときの名前は %s です（pip での名前は %s）。" % (m["import_as"], m["asked"]))
            if not m["shadow"]:
                print("それでもエラーになるときは、エディタやバッチが別の Python を使っています。次の Python を指定してください。\n  " + me["path"])
        else:
            print(c("今の Python には入っていません。", "31"))
            if m["note"]:
                print(m["note"])
            if m["commands"]:
                if m.get("venv_needed"):
                    print("この Python は OS が管理しているため、仮想環境を作って入れます。")
                else:
                    print("次のコマンドで、今の Python に入ります。")
                for line in m["commands"]:
                    print(c("  " + line, "1"))
                if m.get("venv_needed") and os.path.exists("/etc/debian_version"):
                    print("（venv が作れないときは sudo apt install python3-venv を先に実行してください）")
                pn = m["pip_name"]
                if pip_key(pn) != pip_key(m["name"]) and pip_key(pn) != pip_key(m["asked"]) and m["name"].split(".")[0] not in REMOVED:
                    print("（import するときの名前は %s、pip での名前は %s です）" % (m["name"], pn))
            if m["have"]:
                print("すでに入っている Python で動かすこともできます。\n" + c("  %s スクリプト名.py" % quote(m["have"][0]), "1"))
        if m["shadow"]:
            print(c("[注意]", "33") + " 今のフォルダに同じ名前のファイルがあります: %s\n    本物の代わりにこちらが読み込まれます。別の名前に変え、__pycache__ も消してください。" % m["shadow"])
        print("")
    if not names and rep["failed"]:
        print(c("起動できなかった Python", "1"))
        for p in rep["failed"]:
            print("  " + c(p, "2"))
        print("")
    for w in rep["warnings"]:
        print("%s %s" % (c("[注意]", "33"), w))
    if not names and not rep["warnings"]:
        print("python と pip の向き先はそろっています。")


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="pydoko", description="どの Python に何が入っているかを調べます。何もインストールしません。",
        epilog="終了コード: 0 = 今の Python に全部入っている / 1 = 入っていないものがある / 2 = 指定の間違い・調べられない")
    ap.add_argument("module", nargs="*", help="調べるライブラリ（import に書く名前でも、pip の名前でもよい）")
    ap.add_argument("--python", metavar="PATH", help="「今の Python」として調べる Python（エディタが使う Python など）")
    ap.add_argument("--no-local", action="store_true", help="今のフォルダとその上にある venv / .venv / env を調べない")
    ap.add_argument("--json", action="store_true", help="結果を JSON で出す")
    ap.add_argument("--no-color", action="store_true", help="色をつけない（環境変数 NO_COLOR でも同じ）")
    ap.add_argument("--version", action="version", version="pydoko " + __version__)
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    names = []
    for n in a.module:
        n = n.strip()
        if not NAME_RE.match(n):
            print("pydoko: ライブラリの名前として読めません: " + n, file=sys.stderr)
            return 2
        if n not in names:
            names.append(n)
    python = None
    if a.python:
        python = a.python if os.path.isfile(a.python) else next(iter(on_path([a.python])), None)
        if not python:
            print("pydoko: Python が見つかりません: " + a.python, file=sys.stderr)
            return 2
        python = os.path.abspath(python)
    rep = analyze(names, python=python, local=not a.no_local)
    if not rep:
        print("pydoko: この Python を調べられませんでした: " + (python or sys.executable), file=sys.stderr)
        return 2
    code = 1 if any(not m["found"] for m in rep["modules"]) else 0
    if a.json:
        print(json.dumps(to_json(rep), ensure_ascii=False, indent=2))
        return code
    if a.no_color or os.environ.get("NO_COLOR"):
        color = False
    elif os.environ.get("FORCE_COLOR"):
        color = True
    else:
        color = hasattr(sys.stdout, "isatty") and sys.stdout.isatty()
    if color and WIN:
        enable_vt()
    render(rep, color)
    return code


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
