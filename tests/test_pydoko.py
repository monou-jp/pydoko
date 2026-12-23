import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
TOOL = str(Path(__file__).resolve().parents[1] / "pydoko.py")
class T(unittest.TestCase):
    def go(self, *a, exe=sys.executable, cwd=None, env=None):
        r = subprocess.run([str(exe), TOOL] + list(a), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=cwd, env=dict(os.environ, PYTHONIOENCODING="utf-8", **(env or {}))); return r.returncode, r.stdout.decode("utf-8")
    def test_overview(self): c, o = self.go(); self.assertEqual(c, 0, o); self.assertIn("今の Python", o)
    def test_stdlib(self): self.assertEqual(self.go("json")[0], 0)
    def test_missing(self): c, o = self.go("nai_module_x"); self.assertEqual(c, 1); self.assertIn("-m pip install nai_module_x", o); self.assertEqual(self.go("a; b")[0], 2)
    def test_names(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run([sys.executable, "-m", "venv", "--without-pip", d + "/venv"], check=True); py = Path(d) / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            for n in ("cv2", "opencv-python"): c, o = self.go(n, exe=py, cwd=d); self.assertEqual(c, 1); self.assertIn("pip install opencv-python", o); self.assertIn("ensurepip", o); self.assertIn("仮想環境", o)
            j = json.loads(self.go("--json", "cv2", cwd=d)[1]); self.assertTrue(any(p["venv"] for p in j["pythons"]))      # 今のフォルダの仮想環境も見つける
    def test_shadow(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "random.py").write_text("x"); c, o = self.go("random", cwd=d); self.assertIn("同じ名前のファイル", o); self.assertEqual(c, 0)
            (Path(d) / "nai_y.py").write_text("raise SystemExit(9)"); c, o = self.go("nai_y", cwd=d); self.assertEqual(c, 1); self.assertIn("同じ名前", o)
    @unittest.skipIf(sys.version_info < (3, 13), "3.13 以降")
    def test_removed(self): c, o = self.go("cgi"); self.assertTrue(c == 0 or "legacy-cgi" in o)
if __name__ == "__main__": unittest.main()
