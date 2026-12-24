# -*- coding: utf-8 -*-
"""pydoko のテスト。  python -m unittest discover -s tests -v"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = str(ROOT / "pydoko.py")
sys.path.insert(0, str(ROOT))
import pydoko  # noqa: E402

WIN = os.name == "nt"
HAS_METADATA = sys.version_info >= (3, 8)


def venv_python(d):
    return Path(d) / ("Scripts/python.exe" if WIN else "bin/python")


def make_venv(d):
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(Path(d) / "venv")], check=True)
    return venv_python(Path(d) / "venv")


def site_packages(py):
    out = subprocess.run([str(py), "-c", "import sysconfig; print(sysconfig.get_paths()['purelib'])"],
                         stdout=subprocess.PIPE, check=True)
    return Path(out.stdout.decode().strip())


def fake_dist(site, dist, version, top, with_module=True):
    """ネットにつながずに、pip で入れたのと同じ形のパッケージを作る"""
    info = site / ("%s-%s.dist-info" % (dist.replace("-", "_"), version))
    info.mkdir()
    (info / "METADATA").write_text("Metadata-Version: 2.1\nName: %s\nVersion: %s\n" % (dist, version))
    (info / "top_level.txt").write_text(top + "\n")
    if with_module:
        (site / top).mkdir()
        (site / top / "__init__.py").write_text("")


class CLI(unittest.TestCase):
    def go(self, *args, exe=sys.executable, cwd=None, env=None):
        e = dict(os.environ, PYTHONIOENCODING="utf-8")
        for k in ("NO_COLOR", "FORCE_COLOR", "PYTHONPATH", "PYTHONHOME"):
            e.pop(k, None)
        e.update(env or {})
        r = subprocess.run([str(exe), TOOL] + [str(a) for a in args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=cwd, env=e)
        return r.returncode, r.stdout.decode("utf-8")

    def test_overview(self):
        c, o = self.go()
        self.assertEqual(c, 0, o)
        self.assertIn("今この画面で動いている Python", o)
        self.assertIn("← 今の Python", o)

    def test_stdlib(self):
        c, o = self.go("json")
        self.assertEqual(c, 0, o)
        self.assertIn("今の Python には入っています", o)

    def test_missing(self):
        c, o = self.go("nai_module_x")
        self.assertEqual(c, 1, o)
        self.assertIn("-m pip install nai_module_x", o)

    def test_bad_name(self):
        for bad in ("a; b", "../x", "-x y", "a b"):
            self.assertEqual(self.go(bad)[0], 2, bad)

    def test_many(self):
        c, o = self.go("json", "nai_module_x", "json")
        self.assertEqual(c, 1, o)
        self.assertEqual(o.count("の有無"), 2)          # 同じ名前は1回だけ

    def test_version(self):
        c, o = self.go("--version")
        self.assertEqual(c, 0)
        self.assertIn(pydoko.__version__, o)

    def test_venv_and_names(self):
        with tempfile.TemporaryDirectory() as d:
            py = make_venv(d)
            for n in ("cv2", "opencv-python"):
                c, o = self.go(n, exe=py, cwd=d)
                self.assertEqual(c, 1, o)
                self.assertIn("pip install opencv-python", o)
                self.assertIn("ensurepip", o)
                self.assertIn("仮想環境", o)
            j = json.loads(self.go("--json", "cv2", cwd=d)[1])          # 今のフォルダの仮想環境も見つける
            self.assertTrue(any(p["venv"] for p in j["pythons"]))
            j = json.loads(self.go("--json", "--no-local", "cv2", cwd=d)[1])
            self.assertFalse(any(p["venv"] for p in j["pythons"]))
            c, o = self.go("--python", py, "json", cwd=d)
            self.assertEqual(c, 0, o)
            self.assertIn("仮想環境  ← 今の Python", o)

    def test_venv_needs_pyvenv_cfg(self):
        """pyvenv.cfg のない venv フォルダは実行しない"""
        with tempfile.TemporaryDirectory() as d:
            exe = venv_python(Path(d) / "venv")
            exe.parent.mkdir(parents=True)
            exe.write_bytes(b"")
            cwd = os.getcwd()
            try:
                os.chdir(d)
                self.assertEqual(pydoko.local_venvs(), [])
            finally:
                os.chdir(cwd)

    def test_bad_python_option(self):
        self.assertEqual(self.go("--python", "no_such_python_x")[0], 2)

    @unittest.skipUnless(HAS_METADATA, "importlib.metadata は 3.8 以降")
    def test_dist_name_and_broken(self):
        with tempfile.TemporaryDirectory() as d:
            py = make_venv(d)
            site = site_packages(py)
            fake_dist(site, "fake-dist-y", "1.2.3", "fk_mod")
            fake_dist(site, "brokenpkg-x", "0.1", "brokenpkg_x", with_module=False)
            c, o = self.go("fake-dist-y", exe=py, cwd=d)
            self.assertEqual(c, 0, o)
            self.assertIn("import するときの名前は fk_mod", o)
            self.assertIn("1.2.3", o)
            c, o = self.go("brokenpkg_x", exe=py, cwd=d)
            self.assertEqual(c, 1, o)
            self.assertIn("本体が見つかりません", o)
            self.assertIn("--force-reinstall", o)

    def test_shadow(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "random.py").write_text("x")
            c, o = self.go("random", cwd=d)
            self.assertIn("同じ名前のファイル", o)
            self.assertEqual(c, 0)
            (Path(d) / "nai_y.py").write_text("raise SystemExit(9)")
            c, o = self.go("nai_y", cwd=d)
            self.assertEqual(c, 1)
            self.assertIn("同じ名前", o)

    def test_does_not_run_local_files(self):
        """調べるだけで、今のフォルダの自作ファイルは実行しない"""
        with tempfile.TemporaryDirectory() as d:
            mark = Path(d) / "ran.txt"
            code = "open(%r, 'w').write('x')\n" % str(mark)
            for n in ("nai_z.py", "sitecustomize.py", "json.py"):
                (Path(d) / n).write_text(code)
            self.go("nai_z", "json", cwd=d)
            self.assertFalse(mark.exists())
            # pydoko.py を自作ファイルと同じフォルダに置いて実行しても、標準ライブラリを横取りされない
            for n in ("queue.py", "argparse.py", "glob.py", "subprocess.py", "__future__.py"):
                (Path(d) / n).write_text(code)
            local_tool = Path(d) / "pydoko.py"
            local_tool.write_bytes(Path(TOOL).read_bytes())
            r = subprocess.run([sys.executable, str(local_tool), "json"], cwd=d, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            self.assertEqual(r.returncode, 0, r.stdout.decode("utf-8", "replace"))
            self.assertFalse(mark.exists())

    def test_json(self):
        c, o = self.go("--json", "json", "nai_module_x")
        self.assertEqual(c, 1)
        j = json.loads(o)
        for k in ("pydoko", "current", "modules", "pythons", "commands", "pips", "warnings"):
            self.assertIn(k, j)
        self.assertEqual([m["name"] for m in j["modules"]], ["json", "nai_module_x"])
        self.assertTrue(j["modules"][0]["found"])
        self.assertIn("-m pip install nai_module_x", j["modules"][1]["commands"][-1])
        self.assertEqual(j["module"], "json")                   # 1.0 との互換

    def test_color(self):
        self.assertIn("\033[", self.go("json", env={"FORCE_COLOR": "1"})[1])
        self.assertNotIn("\033[", self.go("json", "--no-color", env={"FORCE_COLOR": "1"})[1])
        self.assertNotIn("\033[", self.go("json", env={"FORCE_COLOR": "1", "NO_COLOR": "1"})[1])

    def test_env_warnings(self):
        c, o = self.go(env={"PYTHONPATH": "zz_nowhere"})
        self.assertIn("PYTHONPATH", o)

    @unittest.skipIf(sys.version_info < (3, 13), "3.13 以降")
    def test_removed(self):
        c, o = self.go("cgi")
        self.assertTrue(c == 0 or "legacy-cgi" in o, o)


class Unit(unittest.TestCase):
    def test_resolve_name(self):
        self.assertEqual(pydoko.resolve_name("opencv-python"), ("cv2", True))
        self.assertEqual(pydoko.resolve_name("Pillow"), ("PIL", True))
        self.assertEqual(pydoko.resolve_name("PIL"), ("PIL", False))
        self.assertEqual(pydoko.resolve_name("setuptools"), ("setuptools", False))
        self.assertEqual(pydoko.resolve_name("pywin32"), ("win32api", True))
        self.assertEqual(pydoko.resolve_name("some-thing"), ("some_thing", True))

    def test_vtuple(self):
        self.assertTrue(pydoko.vtuple("3.13.1") >= pydoko.vtuple("3.13"))
        self.assertFalse(pydoko.vtuple("3.9.0") >= pydoko.vtuple("3.12"))

    def test_script_python(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "pip"
            p.write_bytes(b"#!/opt/py/bin/python3.12 -s\nimport sys\n")
            self.assertEqual(pydoko.script_python(str(p)), "/opt/py/bin/python3.12")
            p.write_bytes(b"#!/bin/sh\n'''exec' \"/a b/python\" \"$0\" \"$@\"\n' '''\nimport sys\n")
            self.assertEqual(pydoko.script_python(str(p)), "/a b/python")
            p.write_bytes(b"import sys\n")
            self.assertIsNone(pydoko.script_python(str(p)))
            self.assertIsNone(pydoko.script_python(str(Path(d) / "none")))

    @unittest.skipUnless(WIN, "Windows のみ")
    def test_script_python_exe(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "pip.exe"
            for tail in (b"\n", b"\r\n", b"\n\r\n"):
                p.write_bytes(b"MZ launcher #! code" + b"#!C:\\Py 3\\python.exe" + tail + b"PK\x03\x04rest")
                self.assertEqual(pydoko.script_python(str(p)), "C:\\Py 3\\python.exe")
            p.write_bytes(b'MZ#!"C:\\Program Files\\Python\\python.exe"\nPK\x03\x04')
            self.assertEqual(pydoko.script_python(str(p)), "C:\\Program Files\\Python\\python.exe")

    def test_on_path_skips_relative(self):
        old = os.environ.get("PATH", "")
        try:
            os.environ["PATH"] = os.pathsep.join([".", "relative_dir", ""])
            self.assertEqual(pydoko.on_path(["python", "python3"]), [])
        finally:
            os.environ["PATH"] = old

    def test_quote(self):
        self.assertEqual(pydoko.quote("C:\\Program Files\\x.exe"), '"C:\\Program Files\\x.exe"')
        self.assertEqual(pydoko.quote("/usr/bin/python3"), "/usr/bin/python3")


if __name__ == "__main__":
    unittest.main()
