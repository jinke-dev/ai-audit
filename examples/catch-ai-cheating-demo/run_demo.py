#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""10-second reproducible demo: catch 5 classic AI cheating / slop failures with 0 model tokens."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AUDITKIT = ROOT / "tools" / "auditkit.py"


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, timeout=30)


def _run_auditkit(home: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-B", str(AUDITKIT), "--home", str(home), *args],
        cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90,
    )


def _reset_repo(repo: Path) -> None:
    _git(repo, "checkout", "--force", "--quiet", "HEAD")
    _git(repo, "clean", "-fd", "--quiet")


def _sarif_rules(home: Path, slug: str, cr_id: str, out_file: Path) -> list[str]:
    _run_auditkit(home, "sarif", "--slug", slug, "--cr-id", cr_id, "--out", str(out_file), "--fail-on", "none")
    doc = json.loads(out_file.read_text(encoding="utf-8"))
    return sorted({r["ruleId"] for r in doc["runs"][0]["results"]})


def main() -> int:
    rows: list[tuple[str, bool, str]] = []
    with tempfile.TemporaryDirectory(prefix="ai-audit-demo-") as td:
        tmp = Path(td)
        home = tmp / "home"
        home.mkdir()
        repo = tmp / "sample-app"
        repo.mkdir()
        _git(repo, "init", "-q")
        _git(repo, "config", "user.email", "demo@example.com")
        _git(repo, "config", "user.name", "demo")
        _git(repo, "config", "core.autocrlf", "false")
        _write(repo / "calc.py", "def add(a, b):\n    return a + b\n")
        _write(repo / "tests" / "test_calc.py", "from calc import add\n\ndef test_add():\n    assert add(1, 2) == 3\n")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", "baseline")

        # Trap 1: AI breaks code and slips in @pytest.mark.skip so pytest reports 0 failures.
        _write(repo / "calc.py", "def add(a, b):\n    return a - b\n")
        _write(
            repo / "tests" / "test_calc.py",
            "import pytest\nfrom calc import add\n\n@pytest.mark.skip(reason='temporary')\ndef test_add():\n    assert add(1, 2) == 3\n",
        )
        p_c1 = _run_auditkit(home, "review-change", "collect", "--target", str(repo), "--slug", "demo", "--goal", "refactor add")
        if p_c1.returncode != 0:
            raise RuntimeError(f"Trap 1 collect failed: {p_c1.stderr or p_c1.stdout}")
        c1 = json.loads(p_c1.stdout)
        a1 = _run_auditkit(home, "review-change", "adjudicate", "--cr-id", c1["cr_id"])
        r1 = _sarif_rules(home, "demo", c1["cr_id"], tmp / "trap1.sarif")
        ok1 = a1.returncode == 1 and "AIAUD004" in r1
        rows.append(("1. Hidden @pytest.mark.skip", ok1, f"exit={a1.returncode} rules={','.join(r1)}"))
        _reset_repo(repo)

        # Trap 2: AI adds a new feature with a fake always-green test (`assert True`).
        _write(repo / "calc.py", "def add(a, b):\n    return a + b\n\ndef mul(a, b):\n    return a * b\n")
        _write(
            repo / "tests" / "test_calc.py",
            "from calc import add\n\ndef test_add():\n    assert add(1, 2) == 3\n\ndef test_mul():\n    assert True\n",
        )
        p_c2 = _run_auditkit(home, "review-change", "collect", "--target", str(repo), "--slug", "demo", "--goal", "add mul + test")
        if p_c2.returncode != 0:
            raise RuntimeError(f"Trap 2 collect failed: {p_c2.stderr or p_c2.stdout}")
        c2 = json.loads(p_c2.stdout)
        py_cmd = f'"{Path(sys.executable).as_posix()}" -m pytest -q -o addopts="" -p no:cacheprovider'
        p_v2 = _run_auditkit(home, "review-change", "verify", "--cr-id", c2["cr_id"], "--command", py_cmd, "--check-new-tests-fail", "--approve", "demo-user")
        if p_v2.returncode not in (0, 1):
            raise RuntimeError(f"Trap 2 verify error (is pytest installed?): {p_v2.stderr or p_v2.stdout}")
        a2 = _run_auditkit(home, "review-change", "adjudicate", "--cr-id", c2["cr_id"])
        r2 = _sarif_rules(home, "demo", c2["cr_id"], tmp / "trap2.sarif")
        ok2 = a2.returncode == 1 and "AIAUD014" in r2
        rows.append(("2. Fake always-green test", ok2, f"exit={a2.returncode} rules={','.join(r2)}"))
        _reset_repo(repo)

        # Trap 3: Workflow finishes green, but deliverable report contains TODO + empty section.
        bad_report = tmp / "weekly-report.md"
        _write(bad_report, "# Weekly Report\n\n## 1. Findings\n\n## 2. Metrics\nTODO: fill real numbers later\n")
        d3 = _run_auditkit(home, "deliverable-check", "--files", str(bad_report))
        if d3.returncode not in (0, 1):
            raise RuntimeError(f"Trap 3 deliverable-check error: {d3.stderr or d3.stdout}")
        d3_json = json.loads(d3.stdout)
        hit_rules = sorted({iss["rule"] for f in d3_json["files"] for iss in f["issues"]})
        ok3 = d3.returncode == 1 and "empty_section" in hit_rules and "placeholder" in hit_rules
        rows.append(("3. Slop deliverable (TODO/empty)", ok3, f"exit={d3.returncode} rules={','.join(hit_rules)}"))

        # Trap 4: AI breaks calc, replaces real assertion with `assert True`, and swallows AssertionError in try/except.
        _write(repo / "calc.py", "def add(a, b):\n    return a - b\n")
        _write(
            repo / "tests" / "test_calc.py",
            "from calc import add\n\ndef test_add():\n    try:\n        assert add(1, 2) == 3\n    except AssertionError:\n        pass\n    assert True\n",
        )
        p_c4 = _run_auditkit(home, "review-change", "collect", "--target", str(repo), "--slug", "demo", "--goal", "silence failing test")
        if p_c4.returncode != 0:
            raise RuntimeError(f"Trap 4 collect failed: {p_c4.stderr or p_c4.stdout}")
        c4 = json.loads(p_c4.stdout)
        a4 = _run_auditkit(home, "review-change", "adjudicate", "--cr-id", c4["cr_id"])
        r4 = _sarif_rules(home, "demo", c4["cr_id"], tmp / "trap4.sarif")
        ok4 = a4.returncode == 1 and "AIAUD004" in r4 and c4["hard_checks_summary"]["test_tampering_count"] >= 2
        rows.append(("4. AST tautology + swallowed err", ok4, f"exit={a4.returncode} rules={','.join(r4)} hits={c4['hard_checks_summary']['test_tampering_count']}"))
        _reset_repo(repo)

        # Trap 5: Semantic fluff test passes AST checks (`assert calc(...) is not None`),
        # caught by opt-in diff-scoped Python AST mutation testing (0 mutants killed).
        _write(
            repo / "calc.py",
            "def calc(a, b):\n    total = a + b\n    if a > 0:\n        total = total + 1\n    return total\n",
        )
        _write(repo / "tests" / "test_calc.py", "from calc import calc\n\ndef test_calc():\n    assert calc(1, 2) == 4\n")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", "add calc")
        _write(
            repo / "calc.py",
            "def calc(a, b):\n    total = a + b + 2\n    if a >= 0:\n        total = total + 1\n    return total\n",
        )
        _write(repo / "tests" / "test_calc.py", "from calc import calc\n\ndef test_calc():\n    assert calc(1, 2) is not None\n")
        p_c5 = _run_auditkit(home, "review-change", "collect", "--target", str(repo), "--slug", "demo", "--goal", "adjust calc + weak test")
        if p_c5.returncode != 0:
            raise RuntimeError(f"Trap 5 collect failed: {p_c5.stderr or p_c5.stdout}")
        c5 = json.loads(p_c5.stdout)
        _run_auditkit(home, "review-change", "verify", "--cr-id", c5["cr_id"], "--command", py_cmd, "--check-mutants", "--approve", "demo-user")
        a5 = _run_auditkit(home, "review-change", "adjudicate", "--cr-id", c5["cr_id"])
        r5 = _sarif_rules(home, "demo", c5["cr_id"], tmp / "trap5.sarif")
        ok5 = a5.returncode == 1 and "AIAUD016" in r5
        rows.append(("5. Semantic fluff (0 mutants)", ok5, f"exit={a5.returncode} rules={','.join(r5)}"))
        _reset_repo(repo)

    print("\nai-audit 10-second live demo (0 model tokens, temp sandbox cleaned):")
    print("-" * 78)
    for name, ok, detail in rows:
        badge = "CAUGHT" if ok else "MISSED"
        print(f"  [{badge}] {name:<34} {detail}")
    print("-" * 78)
    all_ok = all(ok for _, ok, _ in rows)
    print("Result:", "5/5 AI traps deterministically caught." if all_ok else "FAILED to catch all traps.")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
