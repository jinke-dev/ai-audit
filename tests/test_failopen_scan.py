import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

from auditlib.core import read_text  # noqa: E402
from auditlib.failopen import failopen_payload  # noqa: E402


class FailopenScanTest(unittest.TestCase):
    def test_detects_swallow_and_failopen_cues(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            p = root / "pkg" / "stage.py"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(
                "def get():\n"
                "    try:\n"
                "        return fetch()\n"
                "    except Exception:\n"
                "        return []\n"
                "# 图是加分项，不挡写\n",
                encoding="utf-8",
            )
            out = failopen_payload(root, ["pkg/stage.py"], read_text)
            self.assertGreaterEqual(out["swallow_except_count"], 1)
            self.assertGreaterEqual(out["optional_cue_count"], 1)
            self.assertEqual(out["swallow_samples"][0]["path"], "pkg/stage.py")
            self.assertEqual(out["swallow_samples"][0]["line"], 4)

    def test_detects_empty_assign_swallow_and_groups_by_file(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            a = root / "pkg" / "images.py"
            b = root / "pkg" / "other.py"
            a.parent.mkdir(parents=True, exist_ok=True)
            a.write_text(
                "def grab():\n"
                "    try:\n"
                "        return fetch()\n"
                "    except Exception:  # noqa\n"
                "        urls = []\n"
                "        return urls\n"
                "def grab2():\n"
                "    try:\n"
                "        return fetch()\n"
                "    except OSError:\n"
                "        pass\n",
                encoding="utf-8",
            )
            b.write_text(
                "def x():\n"
                "    try:\n"
                "        return 1\n"
                "    except Exception:\n"
                "        return None\n",
                encoding="utf-8",
            )
            out = failopen_payload(root, ["pkg/images.py", "pkg/other.py"], read_text)
            self.assertEqual(out["swallow_except_count"], 3)
            self.assertEqual(out["swallow_samples"][0]["path"], "pkg/images.py")
            self.assertEqual(out["swallow_samples"][0]["line"], 4)
            self.assertEqual(
                out["swallow_by_file"][0], {"path": "pkg/images.py", "count": 2}
            )
            self.assertEqual(
                out["swallow_by_file"][1], {"path": "pkg/other.py", "count": 1}
            )

    def test_clean_code_has_zero_cues(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            p = root / "pkg" / "ok.py"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("def f():\n    raise RuntimeError('x')\n", encoding="utf-8")
            out = failopen_payload(root, ["pkg/ok.py"], read_text)
            self.assertEqual(out["swallow_except_count"], 0)
            self.assertEqual(out["optional_cue_count"], 0)


if __name__ == "__main__":
    unittest.main()
