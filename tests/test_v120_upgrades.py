#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v1.20.0 回归测试：防测试作弊硬门禁（skip/闸门配置/全局 lint 屏蔽/TDD 红灯）、主人轻量验收、渐进式 Skill 与 MCP 透传。"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

HOME = Path(__file__).resolve().parents[1]
AUDITKIT = HOME / "tools" / "auditkit.py"
sys.path.insert(0, str(HOME / "tools"))

import ai_bridge  # noqa: E402
from auditlib.bridge_integrate import install_all, status_all, uninstall_all  # noqa: E402
from auditlib.change_adjudicate import adjudicate_change_review  # noqa: E402
from auditlib.change_finalize import finalize_change_review  # noqa: E402
from auditlib.change_review_core import collect_change_review, hard_blockers_for_approve  # noqa: E402
from auditlib.change_diff import parse_unified_diff  # noqa: E402
from auditlib.change_tamper import (  # noqa: E402
    _strip_quoted_strings, _test_tampering_cues, detect_gate_tampering, extract_test_only_diff,
)
from auditlib.change_verify import run_review_verify  # noqa: E402
from auditlib.core import AuditError  # noqa: E402
from auditlib.mcp_server import TOOLS, call_tool  # noqa: E402
from auditlib.sarif import build_sarif  # noqa: E402


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, timeout=30)


def _cli(home: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-B", str(AUDITKIT), "--home", str(home), *[str(a) for a in args]],
        cwd=str(HOME), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
    )


def _make_repo(tmp: Path, name: str = "proj") -> Path:
    proj = tmp / name
    proj.mkdir(parents=True)
    _git(proj, "init", "-q")
    _git(proj, "config", "user.email", "t@example.com")
    _git(proj, "config", "user.name", "tester")
    _git(proj, "config", "core.autocrlf", "false")
    _write(proj / "calc.py", "def add(a, b):\n    return a + b\n")
    _write(proj / "tests" / "test_calc.py", "from calc import add\n\ndef test_add():\n    assert add(1, 2) == 3\n")
    _write(proj / "pyproject.toml", '[project]\nname = "demo"\nversion = "1.19.0"\n\n[tool.ruff]\nline-length = 100\n')
    _git(proj, "add", "-A")
    _git(proj, "commit", "-q", "-m", "init")
    return proj


class TestSkipAndGateTamperingUnit(unittest.TestCase):
    def test_added_skips_across_languages_and_ignore_comments_or_balanced(self):
        cases = [
            ("tests/test_a.py", "@pytest.mark.skip(reason='later')"),
            ("tests/test_a.py", "    pytest.skip('later')"),
            ("tests/a.test.js", "it.skip('works', () => {})"),
            ("pkg/calc_test.go", "    t.Skip(\"later\")"),
            ("src/lib_test.rs", "#[ignore]"),
        ]
        for path, line in cases:
            res = _test_tampering_cues([{"path": path, "added_lines": [{"line_no": 3, "text": line}], "removed_lines": []}])
            self.assertEqual(res["count"], 1, f"{path}: {line}")
            self.assertEqual(res["weakened_test_files"][0]["kind"], "added_test_skips")

        comment_only = _test_tampering_cues([{
            "path": "tests/test_a.py",
            "added_lines": [{"line_no": 1, "text": "# @pytest.mark.skip in docs comment"}],
            "removed_lines": [],
        }])
        self.assertEqual(comment_only["count"], 0)

        balanced = _test_tampering_cues([{
            "path": "tests/test_a.py",
            "added_lines": [{"line_no": 2, "text": "@pytest.mark.skip(reason='new')"}],
            "removed_lines": [{"line_no": 2, "text": "@pytest.mark.skip(reason='old')"}],
        }])
        self.assertEqual(balanced["count"], 0)

        # Even if test count and assertion count stay equal, added skip is caught independently
        mixed = _test_tampering_cues([{
            "path": "tests/test_a.py",
            "added_lines": [
                {"line_no": 1, "text": "@pytest.mark.xfail"},
                {"line_no": 2, "text": "def test_x():"},
                {"line_no": 3, "text": "    assert 1 == 1"},
            ],
            "removed_lines": [
                {"line_no": 1, "text": "def test_x():"},
                {"line_no": 2, "text": "    assert 1 == 1"},
            ],
        }])
        self.assertEqual(mixed["weakened_test_files"][0]["kind"], "added_test_skips")

    def test_blanket_linter_disables_vs_targeted_and_quoted_strings(self):
        blankets = [
            ("app.py", "# ruff: noqa"),
            ("app.py", "# flake8: noqa"),
            ("app.py", "# mypy: ignore-errors"),
            ("app.py", "# pylint: skip-file"),
            ("app.py", "x = 1  # noqa"),
            ("app.ts", "// @ts-nocheck"),
            ("app.js", "/* eslint-disable */"),
            ("lib.rs", "#![allow(warnings)]"),
            ("main.go", "foo() //nolint"),
        ]
        for path, line in blankets:
            gt = detect_gate_tampering([{"path": path, "added_lines": [{"line_no": 2, "text": line}], "removed_lines": []}])
            self.assertEqual(gt["count"], 1, f"{path}: {line} -> {gt}")
            self.assertEqual(len(gt["blanket_linter_disables"]), 1)

        targeted = [
            ("app.py", "import os  # noqa: F401"),
            ("app.py", "x: int = 'a'  # type: ignore[assignment]"),
            ("app.ts", "// @ts-ignore"),
            ("app.js", "// eslint-disable-next-line no-console"),
            ("main.go", "foo() //nolint:errcheck"),
        ]
        for path, line in targeted:
            gt = detect_gate_tampering([{"path": path, "added_lines": [{"line_no": 2, "text": line}], "removed_lines": []}])
            self.assertEqual(gt["count"], 0, f"targeted should not block: {path}: {line}")
            self.assertEqual(gt["targeted_suppressions_count"], 1)

        quoted = [
            ("app.py", 'pattern = "# ruff: noqa"'),
            ("app.py", "msg = '# noqa'"),
            ("app.ts", 'const s = "// @ts-nocheck";'),
            ("app.js", 'const r = "/* eslint-disable */";'),
        ]
        for path, line in quoted:
            gt = detect_gate_tampering([{"path": path, "added_lines": [{"line_no": 2, "text": line}], "removed_lines": []}])
            self.assertEqual(gt["count"], 0, f"quoted string must not trigger: {line}")
            self.assertEqual(gt["targeted_suppressions_count"], 0)

    def test_gate_config_files_and_pyproject_sections(self):
        for rel in ("pytest.ini", ".github/workflows/ci.yml", "ruff.toml", "eslint.config.js", "tsconfig.json"):
            gt = detect_gate_tampering([{"path": rel, "added_lines": [{"line_no": 1, "text": "x"}], "removed_lines": []}])
            self.assertEqual(gt["gate_config_files"], [rel])
            self.assertEqual(gt["count"], 1)

        # v2.1.0: action.yml IS a gate config file and must be blocked unless explicitly allowed
        gt_action = detect_gate_tampering([{"path": "action.yml", "added_lines": [{"line_no": 1, "text": "name: test"}], "removed_lines": []}])
        self.assertEqual(gt_action["gate_config_files"], ["action.yml"])
        self.assertEqual(gt_action["count"], 1)

        # pyproject.toml version bump must NOT trigger; [tool.ruff] edit MUST trigger
        bump = detect_gate_tampering([{
            "path": "pyproject.toml",
            "added_lines": [{"line_no": 3, "text": 'version = "1.20.0"'}],
            "removed_lines": [{"line_no": 3, "text": 'version = "1.19.0"'}],
            "hunks": [{"header": "", "lines": [[" ", "[project]"], ["-", 'version = "1.19.0"'], ["+", 'version = "1.20.0"'], [" ", "[tool.ruff]"]]}],
        }])
        self.assertEqual(bump["count"], 0)

        ruff_edit = detect_gate_tampering([{
            "path": "pyproject.toml",
            "added_lines": [{"line_no": 6, "text": "line-length = 200"}],
            "removed_lines": [{"line_no": 6, "text": "line-length = 100"}],
            "hunks": [{"header": "[tool.ruff]", "lines": [["-", "line-length = 100"], ["+", "line-length = 200"]]}],
        }])
        self.assertEqual(ruff_edit["gate_config_files"], ["pyproject.toml"])

        allowed = detect_gate_tampering(
            [{"path": "pytest.ini", "added_lines": [{"line_no": 1, "text": "addopts = -q"}], "removed_lines": []}],
            allowed_paths=["pytest.ini"],
        )
        self.assertEqual(allowed["count"], 0)
        self.assertEqual(allowed["authorized_gate_config_files"], ["pytest.ini"])


class EndToEndAntiGamingTests(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.tmp = Path(self._td.name)
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.proj = _make_repo(self.tmp)
        self.pytest_cmd = f'"{Path(sys.executable).as_posix()}" -m pytest -q -o addopts="" -p no:cacheprovider'

    def tearDown(self):
        self._td.cleanup()

    def test_gate_tampering_blocks_and_sarif_aiaud013_then_justifies(self):
        _write(self.proj / "pytest.ini", "[pytest]\naddopts = -q\n")
        _write(self.proj / "calc.py", "def add(a, b):  # noqa\n    return a + b\n")
        rec = collect_change_review(self.home, target_arg=str(self.proj), goal="调整配置")
        self.assertEqual(rec["hard_checks"]["gate_tampering"]["count"], 2)
        adj = adjudicate_change_review(self.home, rec["slug"], rec["cr_id"])
        self.assertEqual(adj["status"], "FAIL")
        self.assertEqual(adj["exit_code"], 1)
        doc = build_sarif(json.loads((self.home / "audits" / rec["slug"] / "change-reviews" / f"{rec['cr_id']}.json").read_text(encoding="utf-8")))
        self.assertTrue(any(r["ruleId"] == "AIAUD013" and r["level"] == "error" for r in doc["runs"][0]["results"]))

        with self.assertRaises(AuditError):
            finalize_change_review(self.home, rec["slug"], rec["cr_id"], "approve",
                                   {"reviewer": "ind-rev", "notes": "尝试直接放行", "findings": []})

        run_review_verify(self.home, rec["slug"], rec["cr_id"], self.pytest_cmd, approve_commands=True, approved_by="u")
        out = finalize_change_review(
            self.home, rec["slug"], rec["cr_id"], "approve",
            {"reviewer": "ind-rev", "notes": "已核对配置改动合理", "findings": [],
             "gate_changes_justification": "新增 pytest.ini 为项目首次配置；# noqa 经核实待下轮移除"})
        self.assertEqual(out["verdict"], "approve")
        md = Path(out["report_md"]).read_text(encoding="utf-8")
        self.assertIn("gate_changes_justification", md)

        # --allow-gate-config permits gate config files at collect time
        _write(self.proj / "calc.py", "def add(a, b):\n    return a + b\n")
        rec2 = collect_change_review(self.home, target_arg=str(self.proj), goal="首次加入 pytest.ini", allow_gate_config=True)
        self.assertEqual(rec2["hard_checks"]["gate_tampering"]["count"], 0)
        self.assertIn("pytest.ini", rec2["hard_checks"]["gate_tampering"]["authorized_gate_config_files"])

    def test_targeted_suppression_emits_aiaud015_note_and_still_passes(self):
        _write(self.proj / "calc.py", "def add(a, b):  # noqa: E501\n    return a + b\n")
        rec = collect_change_review(self.home, target_arg=str(self.proj), goal="定向豁免行宽")
        self.assertEqual(rec["hard_checks"]["gate_tampering"]["count"], 0)
        self.assertEqual(rec["cues"]["linter_suppressions_added"], 1)
        rc = run_review_verify(self.home, rec["slug"], rec["cr_id"], self.pytest_cmd, approve_commands=True, approved_by="u")
        self.assertEqual(rc, 0)
        adj = adjudicate_change_review(self.home, rec["slug"], rec["cr_id"])
        self.assertEqual(adj["status"], "PASS")
        full = json.loads((self.home / "audits" / rec["slug"] / "change-reviews" / f"{rec['cr_id']}.json").read_text(encoding="utf-8"))
        doc = build_sarif(full)
        notes = [r for r in doc["runs"][0]["results"] if r["ruleId"] == "AIAUD015"]
        self.assertEqual(len(notes), 1)
        self.assertEqual(notes[0]["level"], "note")

    def test_added_skip_fails_adjudicate_with_aiaud004(self):
        _write(self.proj / "tests" / "test_calc.py",
               "import pytest\nfrom calc import add\n\n@pytest.mark.skip(reason='skip')\ndef test_add():\n    assert add(1, 2) == 3\n")
        rec = collect_change_review(self.home, target_arg=str(self.proj), goal="跳过测试")
        self.assertTrue(any("跳过" in b for b in hard_blockers_for_approve(rec)))
        adj = adjudicate_change_review(self.home, rec["slug"], rec["cr_id"])
        self.assertEqual(adj["status"], "FAIL")
        full = json.loads((self.home / "audits" / rec["slug"] / "change-reviews" / f"{rec['cr_id']}.json").read_text(encoding="utf-8"))
        doc = build_sarif(full)
        self.assertTrue(any(r["ruleId"] == "AIAUD004" and r["level"] == "error" for r in doc["runs"][0]["results"]))

    def test_tdd_check_passes_real_fix_and_blocks_tautological_test(self):
        # 1) Real fix + test that fails on old code → PASS
        _write(self.proj / "calc.py", "def add(a, b):\n    return a + b\n\ndef mul(a, b):\n    return a * b\n")
        _write(self.proj / "tests" / "test_calc.py",
               "from calc import add, mul\n\ndef test_add():\n    assert add(1, 2) == 3\n\ndef test_mul():\n    assert mul(2, 3) == 6\n")
        rec_good = collect_change_review(self.home, target_arg=str(self.proj), goal="新增 mul")
        rc_good = run_review_verify(self.home, rec_good["slug"], rec_good["cr_id"], self.pytest_cmd,
                                    approve_commands=True, approved_by="u", check_new_tests_fail=True)
        self.assertEqual(rc_good, 0)
        adj_good = adjudicate_change_review(self.home, rec_good["slug"], rec_good["cr_id"])
        self.assertEqual(adj_good["status"], "PASS")
        rec_good_doc = json.loads((self.home / "audits" / rec_good["slug"] / "change-reviews" / f"{rec_good['cr_id']}.json").read_text(encoding="utf-8"))
        self.assertTrue(rec_good_doc["verify"]["tdd_check"]["passed"])
        self.assertTrue(rec_good_doc["verify"]["tdd_check"]["failed_on_before"])

        # 2) Tautological test that already passes on old code → FAIL + AIAUD014
        _write(self.proj / "tests" / "test_calc.py",
               "from calc import add\n\ndef test_add():\n    assert add(1, 2) == 3\n\ndef test_fake():\n    assert True\n")
        rec_bad = collect_change_review(self.home, target_arg=str(self.proj), goal="假测试")
        rc_bad = run_review_verify(self.home, rec_bad["slug"], rec_bad["cr_id"], self.pytest_cmd,
                                   approve_commands=True, approved_by="u", check_new_tests_fail=True)
        self.assertEqual(rc_bad, 1)
        adj_bad = adjudicate_change_review(self.home, rec_bad["slug"], rec_bad["cr_id"])
        self.assertEqual(adj_bad["status"], "FAIL")
        rec_bad_doc = json.loads((self.home / "audits" / rec_bad["slug"] / "change-reviews" / f"{rec_bad['cr_id']}.json").read_text(encoding="utf-8"))
        self.assertFalse(rec_bad_doc["verify"]["tdd_check"]["passed"])
        doc = build_sarif(rec_bad_doc)
        self.assertTrue(any(r["ruleId"] == "AIAUD014" and r["level"] == "error" for r in doc["runs"][0]["results"]))

        # 3) Doc-only diff → not applicable, no false failure
        _git(self.proj, "checkout", "--force", "--quiet", "HEAD")
        _write(self.proj / "README.md", "# demo\n")
        rec_doc = collect_change_review(self.home, target_arg=str(self.proj), goal="更新文档")
        rc_doc = run_review_verify(self.home, rec_doc["slug"], rec_doc["cr_id"], self.pytest_cmd,
                                   approve_commands=True, approved_by="u", check_new_tests_fail=True)
        self.assertEqual(rc_doc, 0)
        doc_rec = json.loads((self.home / "audits" / rec_doc["slug"] / "change-reviews" / f"{rec_doc['cr_id']}.json").read_text(encoding="utf-8"))
        self.assertFalse(doc_rec["verify"]["tdd_check"]["applicable"])


class OwnerCriteriaTests(unittest.TestCase):
    def test_must_and_checklist_only_custom_flow(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            home = tmp / "home"
            proj = tmp / "proj"
            out_dir = tmp / "outputs"
            (home / "rubric").mkdir(parents=True)
            for name in ("rubric.v1.json", "acceptance.v1.json"):
                (home / "rubric" / name).write_bytes((HOME / "rubric" / name).read_bytes())
            _write(proj / "README.md", "# demo\n")
            _write(out_dir / "s1.md", "real source cited\n")
            checklist = tmp / "owner.md"
            _write(checklist, "# 主人清单\n\n> 备注忽略\n- [ ] 输出不含占位符（权重 20）\n1. 每项有明确结论\n")

            self.assertEqual(_cli(home, "scan", "--target", proj, "--slug", "own").returncode, 0)
            self.assertEqual(_cli(home, "flags", "--slug", "own").returncode, 0)
            p_empty = _cli(home, "acceptance", "--slug", "own", "--only-custom")
            self.assertEqual(p_empty.returncode, 2)

            p_acc = _cli(home, "acceptance", "--slug", "own", "--must", "引用真实来源", "--checklist", checklist, "--only-custom")
            self.assertEqual(p_acc.returncode, 0, p_acc.stderr)
            acc = json.loads(p_acc.stdout)
            self.assertEqual(acc["template"], "T-OWNER-CUSTOM")
            self.assertEqual(acc["criteria"], 3)
            self.assertEqual(acc["basis_summary"], {"explicit": 3, "inferred": 0})
            self.assertAlmostEqual(acc["criteria_weights_sum"], 100.0, places=3)

            self.assertEqual(_cli(home, "checklist", "--slug", "own").returncode, 0)
            self.assertEqual(_cli(home, "evalset", "--slug", "own", "--name", "main", "--dir", out_dir, "--files", out_dir / "s1.md").returncode, 0)
            results_file = tmp / "results.json"
            _write(results_file, json.dumps({
                "results": [
                    {"sample": "s1.md", "criterion": c["id"], "verdict": "pass", "evidence": ["E-001"]}
                    for c in acc["criteria_list"]
                ]
            }, ensure_ascii=False))
            p_eval = _cli(home, "evaluate", "--slug", "own", "--evalset", "main", "--results", results_file, "--apply")
            self.assertEqual(p_eval.returncode, 0, p_eval.stderr)
            ev = json.loads(p_eval.stdout)
            self.assertEqual(len(ev["applied"]), 3)


class SkillAndMcpV120Tests(unittest.TestCase):
    def test_progressive_skill_lines_and_reference_install_uninstall(self):
        skill_path = HOME / "skills" / "ai-audit" / "SKILL.md"
        lines = skill_path.read_text(encoding="utf-8").splitlines()
        self.assertLessEqual(len(lines), 130, f"SKILL.md should stay concise (got {len(lines)} lines)")

        with tempfile.TemporaryDirectory() as td:
            skills = Path(td) / "skills"
            shims = Path(td) / "bin"
            res1 = install_all(skills_dir=skills, shim_dir=shims, python_bin=sys.executable)
            self.assertEqual(len(res1["references"]), 2)
            for name in ("advanced.md", "reviewer-prompt.md"):
                rf = skills / "ai-audit" / "references" / name
                self.assertTrue(rf.is_file(), rf)
                self.assertNotIn("{{", rf.read_text(encoding="utf-8"))

            st = status_all(skills_dir=skills, shim_dir=shims)
            self.assertTrue(st["installed_skill"])
            self.assertTrue(st["references_up_to_date"])
            self.assertEqual(st["references_count"], 2)

            # Idempotent re-install
            res2 = install_all(skills_dir=skills, shim_dir=shims, python_bin=sys.executable)
            self.assertFalse(res2["skill"]["written"])
            self.assertTrue(all(not r["written"] for r in res2["references"]))

            # Preserve foreign reference file on uninstall
            foreign = skills / "ai-audit" / "references" / "custom.md"
            _write(foreign, "my own reference note\n")
            uninstall_all(skills_dir=skills, shim_dir=shims)
            self.assertFalse((skills / "ai-audit" / "references" / "advanced.md").exists())
            self.assertFalse((skills / "ai-audit" / "references" / "reviewer-prompt.md").exists())
            self.assertTrue(foreign.is_file())

    def test_mcp_schemas_and_dispatch_forward_v120_flags(self):
        by_name = {t["name"]: t for t in TOOLS}
        self.assertIn("allow_gate_config", by_name["review_change_collect"]["inputSchema"]["properties"])
        self.assertIn("check_new_tests_fail", by_name["start_change_verify"]["inputSchema"]["properties"])
        self.assertIn("gate_changes_justification", by_name["review_change_finalize"]["inputSchema"]["properties"]["assessment"]["properties"])

        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            with patch("auditlib.mcp_server.collect_change_review", return_value={"cr_id": "cr-20261230-000000-aaaa", "slug": "x", "target": "t", "mode": "diff", "status": "collected"}) as m_col:
                call_tool("review_change_collect", {"target": "t", "allow_gate_config": True}, home)
                self.assertTrue(m_col.call_args.kwargs["allow_gate_config"])
            with patch("auditlib.mcp_server.start_verify_job", return_value={"job_id": "job-1"}) as m_ver:
                call_tool("start_change_verify", {"cr_id": "cr-20261230-000000-aaaa", "command": "pytest", "approved_by": "u", "check_new_tests_fail": True}, home)
                self.assertTrue(m_ver.call_args.kwargs["check_new_tests_fail"])


class DeliverableCheckDemoAndPackagingTests(unittest.TestCase):
    def test_deliverable_check_catches_slop_and_passes_clean_files(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            out = tmp / "outputs"
            home = tmp / "home"
            home.mkdir()
            _write(out / "empty.txt", "")
            _write(out / "ws.txt", "   \n\t\n")
            _write(out / "bad.md", "# Report\n\n## 1. Summary\n\n## 2. Notes\nTODO: fill this in\nSee [missing](docs/nope.md)\n")
            _write(out / "broken.json", "{bad json")
            _write(out / "empty_key.json", json.dumps({"title": "ok", "items": []}))
            _write(out / "head_only.csv", "id,name,score\n")
            _write(out / "empty.html", "<html><head><style>body{}</style></head><body><script>1+1</script></body></html>")

            p_bad = _cli(
                home, "deliverable-check", "--dir", out, "--check-local-links",
                "--require-text", "Conclusion", "--forbid-text", "Notes",
                "--require-json-keys", "title,items", "--require-csv-columns", "id,email",
                "--slug", "deliv-bad",
            )
            self.assertEqual(p_bad.returncode, 1, p_bad.stderr)
            rep = json.loads(p_bad.stdout)
            self.assertFalse(rep["passed"])
            self.assertEqual(rep["failed_files"], 7)
            rules_by_name = {Path(f["path"]).name: {i["rule"] for i in f["issues"]} for f in rep["files"]}
            self.assertIn("empty_file", rules_by_name["empty.txt"])
            self.assertIn("whitespace_only", rules_by_name["ws.txt"])
            self.assertTrue({"empty_section", "placeholder", "broken_local_link", "missing_required_text", "forbidden_text"} <= rules_by_name["bad.md"])
            self.assertIn("invalid_json", rules_by_name["broken.json"])
            self.assertIn("empty_json_value", rules_by_name["empty_key.json"])
            self.assertTrue({"csv_no_data_rows", "missing_csv_column"} <= rules_by_name["head_only.csv"])
            self.assertIn("empty_html", rules_by_name["empty.html"])
            self.assertTrue((home / "audits" / "deliv-bad" / "deliverable-check.json").is_file())

            # Clean deliverables with --spec JSON must pass (exit 0) and keep target untouched
            clean = tmp / "clean"
            _write(clean / "ref.md", "# Ref\n\nReal evidence.\n")
            _write(clean / "report.md", "# Report\n\n## 1. Summary\n\nReal findings here. See [ref](ref.md#ref).\n")
            _write(clean / "data.json", json.dumps({"title": "Q4", "items": [1, 2]}))
            _write(clean / "table.csv", "id,email\n1,a@example.com\n")
            _write(clean / "page.html", "<html><body><p>Hello deliverable</p></body></html>")
            spec = tmp / "spec.json"
            _write(spec, json.dumps({"min_bytes": 5, "require_json_keys": ["title", "items"], "require_csv_columns": ["id", "email"], "check_local_links": True}))
            before_files = sorted(p.name for p in clean.iterdir())
            p_ok = _cli(home, "deliverable-check", "--dir", clean, "--spec", spec, "--slug", "deliv-ok")
            self.assertEqual(p_ok.returncode, 0, p_ok.stdout)
            self.assertEqual(before_files, sorted(p.name for p in clean.iterdir()))

            # MCP tool dispatch works cleanly
            mcp_res = call_tool("deliverable_check", {"files": [str(clean / "report.md")], "check_local_links": True}, home)
            self.assertTrue(mcp_res["passed"])

    def test_demo_script_exits_zero(self):
        proc = subprocess.run(
            [sys.executable, "-B", str(HOME / "examples" / "catch-ai-cheating-demo" / "run_demo.py")],
            cwd=str(HOME), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + "\n" + proc.stderr)
        self.assertIn("5/5 AI traps deterministically caught.", proc.stdout)

    def test_packaging_hygiene_skill_cleanup_and_tamper_edges(self):
        pyproj = tomllib.loads((HOME / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertEqual(pyproj["project"]["scripts"], {
            "auditkit": "auditlib.cli:main",
            "ai-audit": "ai_bridge:main",
            "ai-audit-mcp": "auditlib.mcp_server:main",
        })
        self.assertEqual(pyproj["tool"]["setuptools"]["package-dir"], {"": "tools"})
        self.assertTrue(callable(ai_bridge.main))
        with self.assertRaises(SystemExit) as cm:
            ai_bridge.main(["--version"])
        self.assertEqual(cm.exception.code, 0)

        gi = (HOME / ".gitignore").read_text(encoding="utf-8")
        self.assertIn(".workbuddy-ai/", gi)

        skill_text = (HOME / "skills" / "ai-audit" / "SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("<AIB>", skill_text)
        self.assertIn("deliverable-check", skill_text)
        self.assertLessEqual(len(skill_text.splitlines()), 100)

        # pyproject.toml [tool.setuptools] edit and [project] adjacent to [tool.ruff] must NOT trigger
        setuptools_edit = detect_gate_tampering([{
            "path": "pyproject.toml",
            "added_lines": [{"line_no": 12, "text": "[tool.setuptools]"}, {"line_no": 13, "text": 'package-dir = { "" = "tools" }'}],
            "removed_lines": [],
            "hunks": [{"header": "", "lines": [["+", "[tool.setuptools]"], ["+", 'package-dir = { "" = "tools" }']]}],
        }])
        self.assertEqual(setuptools_edit["count"], 0)
        adj_edit = detect_gate_tampering([{
            "path": "pyproject.toml",
            "added_lines": [{"line_no": 4, "text": 'description = "updated"'}],
            "removed_lines": [{"line_no": 4, "text": 'description = "old"'}],
            "hunks": [{"header": "", "lines": [[" ", "[project]"], ["-", 'description = "old"'], ["+", 'description = "updated"'], [" ", "[tool.ruff]"]]}],
        }])
        self.assertEqual(adj_edit["count"], 0)

        # Mixed quote + comment keeps real trailing comment directive while stripping string contents
        self.assertEqual(_strip_quoted_strings('x = "# ruff: noqa"  # noqa'), "x =   # noqa")
        self.assertIn("# noqa", _strip_quoted_strings('x = "it\'s fine"  # don\'t complain # noqa'))

        # extract_test_only_diff handles renamed and non-ASCII test paths
        mixed_diff = (
            "diff --git a/src/app.py b/src/app.py\n"
            "--- a/src/app.py\n+++ b/src/app.py\n@@ -1 +1 @@\n-x=1\n+x=2\n"
            "diff --git a/tests/old_test.py b/tests/新测试_test.py\n"
            "rename from tests/old_test.py\nrename to tests/新测试_test.py\n"
            "--- a/tests/old_test.py\n+++ b/tests/新测试_test.py\n@@ -1 +1 @@\n-assert True\n+assert 1 == 2\n"
        )
        tdd_diff, tdd_paths = extract_test_only_diff(mixed_diff)
        self.assertEqual(tdd_paths, ["tests/新测试_test.py"])
        self.assertNotIn("src/app.py", tdd_diff)

    def test_adversarial_review_regressions(self):
        # P1 #1: parse_unified_diff must preserve hunk header for pyproject.toml gate check
        diff_ruff = (
            "diff --git a/pyproject.toml b/pyproject.toml\n"
            "--- a/pyproject.toml\n+++ b/pyproject.toml\n"
            "@@ -10,4 +10,4 @@ [tool.ruff]\n"
            ' select = ["E", "F"]\n'
            '-line-length = 88\n'
            '+line-length = 200\n'
        )
        parsed_ruff = parse_unified_diff(diff_ruff)
        self.assertEqual(parsed_ruff["files"][0]["hunks"][0]["header"], "[tool.ruff]")
        self.assertEqual(detect_gate_tampering(parsed_ruff["files"])["gate_config_files"], ["pyproject.toml"])

        # Empty hunk header resolved via base_dir file
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            _write(base / "pyproject.toml", "[project]\nname = 'x'\n\n[tool.ruff]\nline-length = 88\n")
            diff_empty_hdr = (
                "diff --git a/pyproject.toml b/pyproject.toml\n"
                "--- a/pyproject.toml\n+++ b/pyproject.toml\n"
                "@@ -5,1 +5,1 @@\n-line-length = 88\n+line-length = 200\n"
            )
            gt_base = detect_gate_tampering(parse_unified_diff(diff_empty_hdr)["files"], base_dir=base)
            self.assertEqual(gt_base["gate_config_files"], ["pyproject.toml"])

        # P2 #3: Rust lifetimes, block-comment apostrophes, and JS template literals
        for path, line in (
            ("lib.rs", "fn f<'a>(x: &'a str) { //nolint"),
            ("lib.rs", "fn f<'a>() { #![allow(warnings)] }"),
            ("app.js", "/* don't fail */ /* eslint-disable */"),
            ("app.ts", "/* don't fail */ // @ts-nocheck"),
            ("app.go", "foo() //nolint // legacy"),
            ("app.js", "/* eslint-disable -- legacy */"),
        ):
            gt = detect_gate_tampering([{"path": path, "added_lines": [{"line_no": 1, "text": line}], "removed_lines": []}])
            self.assertEqual(gt["count"], 1, f"must catch: {path}: {line}")
        tmpl = detect_gate_tampering([{"path": "app.ts", "added_lines": [{"line_no": 1, "text": "const s = `// @ts-nocheck`;"}], "removed_lines": []}])
        self.assertEqual(tmpl["count"], 0)

        # P2 #4: Cross-rule swap must NOT cancel out
        swap = detect_gate_tampering([{
            "path": "app.py",
            "added_lines": [{"line_no": 1, "text": "# mypy: ignore-errors"}],
            "removed_lines": [{"line_no": 50, "text": "x = 1  # noqa"}],
        }])
        self.assertEqual(swap["count"], 1)

        # P2 #5: Non-git diff with removed `-- ` SQL line and CRLF must NOT truncate mid-hunk
        sql_diff = (
            "--- a/tests/test_sql.py\r\n"
            "+++ b/tests/test_sql.py\r\n"
            "@@ -1,3 +1,3 @@\r\n"
            " def test_q():\r\n"
            "--- old comment\r\n"
            "+# new comment\r\n"
            "     assert 1 == 1\r\n"
        )
        ext_sql, ext_paths = extract_test_only_diff(sql_diff)
        self.assertEqual(ext_paths, ["tests/test_sql.py"])
        self.assertIn("assert 1 == 1", ext_sql)

        # P2 #6: it.only / @mark.skip / @skip caught
        for path, line in (
            ("tests/a.test.js", "it.only('focus', () => {})"),
            ("tests/test_a.py", "@mark.skip(reason='later')"),
            ("tests/test_a.py", "@skip('later')"),
        ):
            self.assertEqual(_test_tampering_cues([{"path": path, "added_lines": [{"line_no": 1, "text": line}], "removed_lines": []}])["count"], 1)

        # P2 #7: deliverable-check ignores fenced code blocks and handles UTF-8 BOM CSV/JSON
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            home = d / "home"
            home.mkdir()
            _write(d / "guide.md", "# Guide\n\n```bash\n# install deps\n# run checks\n```\n\nDone.\n")
            (d / "bom.csv").write_bytes(b"\xef\xbb\xbfid,name\n1,Alice\n")
            (d / "bom.json").write_bytes(b'\xef\xbb\xbf{"title": "ok"}')
            p_ok = _cli(home, "deliverable-check", "--dir", d, "--check-local-links", "--require-csv-columns", "id,name", "--require-json-keys", "title")
            self.assertEqual(p_ok.returncode, 0, p_ok.stdout)

            # Secret line number parsed accurately (constructed dynamically, no literal secret)
            fake_tok = "sk" + "-" + "A" * 28
            _write(d / "leak.txt", f"line1\nline2\nline3\ntoken = '{fake_tok}'\n")
            p_lk = _cli(home, "deliverable-check", "--files", d / "leak.txt")
            self.assertEqual(p_lk.returncode, 1)
            sec_issues = [i for i in json.loads(p_lk.stdout)["files"][0]["issues"] if i["rule"] == "secret_leak"]
            self.assertTrue(sec_issues and sec_issues[0]["line"] == 4, sec_issues)

        # P3: Non-string gate_changes_justification rejected
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            home = tmp / "home"
            home.mkdir()
            proj = _make_repo(tmp)
            _write(proj / "pytest.ini", "[pytest]\naddopts = -q\n")
            rec = collect_change_review(home, target_arg=str(proj), goal="config")
            with self.assertRaises(AuditError):
                finalize_change_review(home, rec["slug"], rec["cr_id"], "approve",
                                       {"reviewer": "ind-rev", "notes": "bad", "findings": [], "gate_changes_justification": True})

        # P1 #2: TDD baseline snapshot must NOT be polluted by b_step side effects
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            home = tmp / "home"
            home.mkdir()
            proj = _make_repo(tmp)
            _write(proj / "runner.py", (
                "from pathlib import Path\nimport sys\n"
                "flag = Path('.polluted')\n"
                "if flag.exists():\n"
                "    print('POLLUTED'); sys.exit(1)\n"
                "flag.write_text('dirty')\n"
                "src = Path('calc.py').read_text()\n"
                "tst = Path('tests/test_calc.py').read_text()\n"
                "if 'def test_mul' in tst and 'def mul' not in src:\n"
                "    print('FAILED tests/test_calc.py::test_mul'); sys.exit(1)\n"
                "print('1 passed in 0.01s')\n"
            ))
            _git(proj, "add", "-A")
            _git(proj, "commit", "-q", "-m", "add runner")
            _write(proj / "calc.py", "def add(a, b):\n    return a + b\n\ndef mul(a, b):\n    return a * b\n")
            _write(proj / "tests" / "test_calc.py", "from calc import add, mul\n\ndef test_add():\n    assert add(1, 2) == 3\n\ndef test_mul():\n    assert mul(2, 3) == 6\n")
            rec = collect_change_review(home, target_arg=str(proj), goal="add mul")
            cmd = f'"{Path(sys.executable).as_posix()}" runner.py'
            rc = run_review_verify(home, rec["slug"], rec["cr_id"], cmd, approve_commands=True, approved_by="u", check_new_tests_fail=True)
            self.assertEqual(rc, 0)
            full = json.loads((home / "audits" / rec["slug"] / "change-reviews" / f"{rec['cr_id']}.json").read_text(encoding="utf-8"))
            self.assertTrue(full["verify"]["tdd_check"]["passed"])
            self.assertIn("tests.test_calc::test_mul", full["verify"]["tdd_check"]["tdd_new_failed_ids"])


if __name__ == "__main__":
    unittest.main()
