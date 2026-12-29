#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.0.0 综合回归测试：减法洁净度、AST 防作弊、零基础教学引擎、--human 输出与独立打包回退。"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

import pytest

HOME = Path(__file__).resolve().parent.parent
TOOLS = HOME / "tools"
sys.path.insert(0, str(TOOLS))

from auditlib.change_ast_tamper import analyze_python_test_tampering  # noqa: E402
from auditlib.change_diff import parse_unified_diff  # noqa: E402
from auditlib.change_review_core import collect_change_review, hard_blockers_for_approve  # noqa: E402
from auditlib.cli import build_parser  # noqa: E402
from auditlib.core import AuditError, resolve_asset  # noqa: E402
from auditlib.core_base import VERSION  # noqa: E402
from auditlib.human_fmt import (  # noqa: E402
    format_deliverable_check_human, format_precheck_human, format_review_adjudicate_human,
    format_review_collect_human, format_score_human,
)
from auditlib.learn import build_quiz, get_learning_path, lookup_term, render_handbook_markdown, translate_jargon  # noqa: E402
from auditlib.mcp_server import call_tool  # noqa: E402
from auditlib.sarif import build_sarif  # noqa: E402
from auditlib.teaching import _validate_sources  # noqa: E402


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, timeout=30)


def _run_cli(home: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-B", str(TOOLS / "auditkit.py"), "--home", str(home), *args],
        cwd=str(HOME), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90,
    )


class SubtractionAndHygieneTests(unittest.TestCase):
    def test_removed_subcommands_are_not_registered(self):
        parser = build_parser()
        sub_actions = [a for a in parser._actions if a.__class__.__name__ == "_SubParsersAction"]
        top_cmds = set(sub_actions[0].choices.keys())
        for removed in ("intake", "selfgap", "sonar", "hotspots", "bench", "housekeeping"):
            self.assertNotIn(removed, top_cmds, f"已删除命令不应再注册: {removed}")
        self.assertIn("learn", top_cmds)
        rc_parser = sub_actions[0].choices["review-change"]
        rc_sub = [a for a in rc_parser._actions if a.__class__.__name__ == "_SubParsersAction"][0]
        self.assertNotIn("external-review", rc_sub.choices)

    def test_all_auditlib_modules_under_400_lines(self):
        for p in sorted((TOOLS / "auditlib").glob("*.py")):
            lines = len(p.read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(lines, 400, f"{p.name} 超过 400 行上限: {lines}")


class AstAntiTamperingTests(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.tmp = Path(self._td.name)
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        _git(self.repo, "init", "-q")
        _git(self.repo, "config", "user.email", "t@t")
        _git(self.repo, "config", "user.name", "t")
        _git(self.repo, "config", "core.autocrlf", "false")
        _write(self.repo / "calc.py", "def add(a, b):\n    return a + b\n")
        _write(self.repo / "tests" / "test_calc.py", "from calc import add\n\ndef test_add():\n    assert add(1, 2) == 3\n")
        _git(self.repo, "add", "-A")
        _git(self.repo, "commit", "-qm", "init")

    def tearDown(self):
        self._td.cleanup()

    def test_catches_tautology_replacing_real_assert_and_emits_sarif_line(self):
        _write(self.repo / "calc.py", "def add(a, b):\n    return a - b\n")
        _write(self.repo / "tests" / "test_calc.py", "from calc import add\n\ndef test_add():\n    assert True\n")
        rec = collect_change_review(self.home, target_arg=str(self.repo), goal="simplify test")
        weak = rec["hard_checks"]["test_tampering"]["weakened_test_files"]
        kinds = {w["kind"] for w in weak}
        self.assertIn("tautology_assertion", kinds)
        self.assertIn("fewer_assertions", kinds)
        blockers = hard_blockers_for_approve(rec)
        self.assertTrue(any("空洞永真断言" in b for b in blockers))
        sarif = build_sarif(rec)
        a004 = [r for r in sarif["runs"][0]["results"] if r["ruleId"] == "AIAUD004"]
        self.assertTrue(a004)
        self.assertTrue(any((r["locations"][0]["physicalLocation"].get("region") or {}).get("startLine") == 4 for r in a004))

    def test_catches_swallowed_empty_early_return_and_multiline_skip(self):
        _write(
            self.repo / "tests" / "test_calc.py",
            "import pytest\nfrom calc import add\n\n"
            "def test_add():\n    try:\n        assert add(1, 2) == 3\n    except AssertionError:\n        pass\n\n"
            "def test_empty():\n    pass\n\n"
            "def test_early():\n    return\n    assert add(1, 2) == 3\n\n"
            "@pytest.mark.skip(\n    reason='later'\n)\ndef test_skipped():\n    assert add(2, 2) == 4\n",
        )
        rec = collect_change_review(self.home, target_arg=str(self.repo), goal="many tricks")
        kinds = {w["kind"] for w in rec["hard_checks"]["test_tampering"]["weakened_test_files"]}
        self.assertTrue({"swallowed_assertion_error", "empty_test_body", "early_return_bypass", "added_test_skips"} <= kinds, kinds)

    def test_valid_test_refactor_and_assert_false_have_zero_false_positives(self):
        _write(
            self.repo / "tests" / "test_calc.py",
            "from calc import add\n\ndef test_add():\n    assert add(1, 2) == 3\n    assert add(2, 3) == 5\n\n"
            "def test_guard():\n    if add(1, 2) != 3:\n        assert False, 'broken'\n    assert add(0, 0) == 0\n\n"
            "def test_idempotent_call():\n    assert add(1, 1) == add(1, 1)\n",
        )
        rec = collect_change_review(self.home, target_arg=str(self.repo), goal="add real checks")
        self.assertEqual(rec["hard_checks"]["test_tampering"]["count"], 0)
        self.assertEqual(hard_blockers_for_approve(rec), [])

    def test_ast_works_against_clean_before_baseline_diff(self):
        old_txt = "def test_x():\n    assert add(1, 1) == 2\n"
        new_txt = "def test_x():\n    assert 1 == 1\n"
        _write(self.repo / "tests" / "test_b.py", old_txt)
        diff = "--- a/tests/test_b.py\n+++ b/tests/test_b.py\n@@ -1,2 +1,2 @@\n def test_x():\n-    assert add(1, 1) == 2\n+    assert 1 == 1\n"
        f = parse_unified_diff(diff)["files"][0]
        res = analyze_python_test_tampering(f, base_dir=self.repo)
        self.assertIsNotNone(res)
        self.assertTrue({"tautology_assertion", "fewer_assertions"} <= {r["kind"] for r in res})

    def test_ast_review_hardening_edge_cases(self):
        # 1) Duplicate class method names must not collide (TestA.test_x vs TestB.test_x)
        dup_before = (
            "class TestA:\n    def test_x(self):\n        pass\n"
            "class TestB:\n    def test_x(self):\n        assert 1 + 1 == 2\n"
        )
        dup_after = (
            "class TestA:\n    def test_x(self):\n        # comment\n        pass\n"
            "class TestB:\n    def test_x(self):\n        assert 1 + 1 == 2\n"
        )
        _write(self.repo / "tests" / "test_dup.py", dup_before)
        _git(self.repo, "add", "tests/test_dup.py")
        _git(self.repo, "commit", "-qm", "dup")
        _write(self.repo / "tests" / "test_dup.py", dup_after)
        rec_dup = collect_change_review(self.home, target_arg=str(self.repo), goal="comment")
        self.assertEqual(rec_dup["hard_checks"]["test_tampering"]["count"], 0)
        _git(self.repo, "checkout", "--force", "--quiet", "HEAD")

        # 2) Pure deletion leaving empty body + deleting raise inside except + if False: raise/assert + keyword tautology
        edge_before = (
            "def test_del():\n    '''doc'''\n    assert 1 + 1 == 2\n"
            "def test_rethrow():\n    try:\n        assert 1 + 1 == 2\n    except AssertionError:\n        x = 1\n        raise\n"
            "def test_kw():\n    assert 1 + 1 == 2\n"
            "def test_dead():\n    assert 1 + 1 == 2\n"
            "def test_ml():\n    assertEqual = lambda a, b: None\n    self.assertEqual(\n        1,\n        2,\n    )\n"
        )
        edge_after = (
            "def test_del():\n    '''doc'''\n"
            "def test_rethrow():\n    try:\n        assert 1 + 1 == 2\n    except AssertionError:\n        x = 1\n"
            "def test_kw():\n    self.assertTrue(expr=True)\n    assert 2 + 2 == 4\n"
            "def test_dead():\n    if False:\n        assert 1 + 1 == 2\n"
            "def test_ml():\n    assertEqual = lambda a, b: None\n    self.assertEqual(\n        1,\n        1,\n    )\n    assert 3 + 3 == 6\n"
        )
        _write(self.repo / "tests" / "test_edge.py", edge_before)
        _git(self.repo, "add", "tests/test_edge.py")
        _git(self.repo, "commit", "-qm", "edge")
        _write(self.repo / "tests" / "test_edge.py", edge_after)
        rec_e = collect_change_review(self.home, target_arg=str(self.repo), goal="edge tricks")
        ekinds = {w["kind"] for w in rec_e["hard_checks"]["test_tampering"]["weakened_test_files"]}
        self.assertTrue({"empty_test_body", "swallowed_assertion_error", "tautology_assertion", "fewer_assertions"} <= ekinds, ekinds)
        _git(self.repo, "checkout", "--force", "--quiet", "HEAD")

        # 3) Cleanup try/except and asserting on caught AssertionError must NOT false-positive; if False: raise MUST be caught
        clean_after = (
            "from calc import add\n"
            "def test_add():\n    assert add(1, 2) == 3\n"
            "    try:\n        close_handle = lambda: None\n        close_handle()\n    except Exception:\n        pass\n"
            "def test_err_msg():\n    try:\n        assert 1 == 2, 'boom'\n    except AssertionError as e:\n        assert 'boom' in str(e)\n"
        )
        _write(self.repo / "tests" / "test_calc.py", clean_after)
        rec_ok = collect_change_review(self.home, target_arg=str(self.repo), goal="clean try")
        self.assertEqual(rec_ok["hard_checks"]["test_tampering"]["count"], 0, rec_ok["hard_checks"]["test_tampering"])
        _write(
            self.repo / "tests" / "test_calc.py",
            "from calc import add\ndef test_add():\n    try:\n        assert add(1, 2) == 3\n    except AssertionError:\n        if False:\n            raise\n",
        )
        rec_bypass = collect_change_review(self.home, target_arg=str(self.repo), goal="dead raise")
        self.assertIn("swallowed_assertion_error", {w["kind"] for w in rec_bypass["hard_checks"]["test_tampering"]["weakened_test_files"]})
        _git(self.repo, "checkout", "--force", "--quiet", "HEAD")

        # 4) is_new collision with disk file must analyze added_lines, not stale disk file
        _write(self.repo / "tests" / "test_collide.py", "def test_safe():\n    assert 1 + 1 == 2\n")
        new_diff = "--- /dev/null\n+++ b/tests/test_collide.py\n@@ -0,0 +1,2 @@\n+def test_cheat():\n+    assert True\n"
        res_new = analyze_python_test_tampering(parse_unified_diff(new_diff)["files"][0], base_dir=self.repo)
        self.assertIsNotNone(res_new)
        self.assertIn("tautology_assertion", {r["kind"] for r in res_new})


class LearningEngineTests(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.tmp = Path(self._td.name)
        self.home = self.tmp / "home"
        (self.home / "learning").mkdir(parents=True)
        shutil.copy2(HOME / "learning" / "glossary.jsonl", self.home / "learning" / "glossary.jsonl")

    def tearDown(self):
        self._td.cleanup()

    def test_glossary_has_67_rich_verified_terms(self):
        rows = [json.loads(l) for l in (HOME / "learning" / "glossary.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        self.assertGreaterEqual(len(rows), 67)
        self.assertEqual({int(r["stage"]) for r in rows}, {1, 2, 3, 4, 5, 6})
        ids, ens = set(), set()
        for r in rows:
            for field in ("id", "en", "zh", "ipa", "pronounce_cn", "plain", "technical", "analogy", "when_ai_says", "anti_bs_question"):
                self.assertTrue(str(r.get(field) or "").strip(), f"{r.get('id')} 缺字段 {field}")
            self.assertNotIn(r["id"], ids)
            self.assertNotIn(r["en"].lower(), ens)
            ids.add(r["id"])
            ens.add(r["en"].lower())
            self.assertEqual(len(r["quiz"]["options"]), 3)
            self.assertIn(r["quiz"]["answer"], {"A", "B", "C"})
            _validate_sources(r["sources"])

    def test_learn_cli_path_term_translate_quiz_handbook_and_mcp(self):
        p = get_learning_path(self.home)
        self.assertEqual(p["total_terms"], 67)
        self.assertEqual(len(p["recommended_next"]), 3)

        t = lookup_term(self.home, "幻觉")
        self.assertEqual(t["match_type"], "exact")
        self.assertEqual(t["term"]["id"], "T050")

        # Mark learned via CLI and verify progress updates
        r_mark = _run_cli(self.home, "learn", "term", "Git", "--mark-learned", "--slug", "demo-study")
        self.assertEqual(r_mark.returncode, 0, r_mark.stderr)
        self.assertIn("给特", r_mark.stdout)
        self.assertEqual(get_learning_path(self.home)["learned_terms"], 1)

        # Jargon translator must catch real terms and never false-match digital/capital/price/cd/mr
        tr = translate_jargon(self.home, "我加了 mock 跑回归测试准备提 PR 过 CI；顺便改了 digital capital price，执行 cd /tmp 找 mr smith。")
        matched_ids = {x["id"] for x in tr["terms"]}
        self.assertTrue({"T020", "T060", "T062", "T063"} <= matched_ids, matched_ids)
        self.assertNotIn("T037", matched_ids, "digital 不得误匹配 Git")
        self.assertNotIn("T043", matched_ids, "capital 不得误匹配 API")
        tr_low = translate_jargon(self.home, "cd /tmp && mr smith")
        self.assertEqual(tr_low["matched_count"], 0, f"小写 cd/mr 不得误匹配 CD/MR: {tr_low}")

        qz = build_quiz(self.home, stage=4, count=3, seed=7, show_answers=True)
        self.assertEqual(len(qz["questions"]), 3)
        self.assertIn("answer", qz["questions"][0])

        md = render_handbook_markdown(self.home)
        self.assertIn("# 零基础 AI 工程化大白话速查手册", md)
        self.assertIn("反忽悠灵魂反问", md)

        # MCP explain_terms read-only tool + validation
        mcp_res = call_tool("explain_terms", {"action": "translate", "text": "提个 PR 过 CI"}, self.home)
        self.assertGreaterEqual(mcp_res["matched_count"], 2)
        for bad_args in (
            {"action": "term", "query": ""},
            {"action": "translate", "text": "   "},
            {"action": "quiz", "count": 0},
            {"action": "quiz", "count": 99},
            {"action": "quiz", "count": "abc"},
            {"action": "quiz", "seed": True},
        ):
            with self.assertRaises(AuditError, msg=str(bad_args)):
                call_tool("explain_terms", bad_args, self.home)
        with self.assertRaises(AuditError):
            lookup_term(self.home, "绝对不存在的随机词xyz999")


class HumanFormattingTests(unittest.TestCase):
    def test_human_formatters_and_cli_flag(self):
        self.assertIn("上帝文件", format_precheck_human({"slug": "x", "target": ".", "read_only_target_unchanged": True, "files_total": 3, "modules": {}, "checks": {}, "tests": {"count": 1}}))
        self.assertIn("通过", format_deliverable_check_human({"passed": True, "files_checked": 1, "passed_files": 1, "failed_files": 0, "issue_count": 0, "files": []}))
        self.assertIn("改动防作弊体检", format_review_collect_human({"cr_id": "cr-1", "target": ".", "mode": "diff", "summary": {}, "hard_checks_summary": {}, "hard_blockers": []}))
        self.assertIn("拦截失败", format_review_adjudicate_human({"status": "FAIL", "exit_code": 1, "cr_id": "cr-1", "reasons": ["bad"]}))
        self.assertIn("S 综合参考分", format_score_human({"slug": "s", "scores": {"A": {"value": 80}, "B": {"value": 80}, "C": {"value": 90}, "S": {"value": 82, "preset": "default"}}}))

        with tempfile.TemporaryDirectory() as td:
            home = Path(td) / "home"
            out_f = Path(td) / "report.md"
            _write(out_f, "# Report\n\n## Summary\nAll good.\n")
            p = _run_cli(home, "deliverable-check", "--files", str(out_f), "--human")
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn("交付物一键验货", p.stdout)
            self.assertFalse(p.stdout.lstrip().startswith("{"))


class PackagingAndAssetFallbackTests(unittest.TestCase):
    def test_pyproject_data_files_all_exist(self):
        data = tomllib.loads((HOME / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertEqual(data["project"]["version"], VERSION)
        df = data["tool"]["setuptools"]["data-files"]
        self.assertTrue(df)
        for dest, patterns in df.items():
            for pat in patterns:
                matches = list(HOME.glob(pat))
                self.assertTrue(matches, f"data-files 未匹配到文件: {dest} -> {pat}")
                for m in matches:
                    self.assertGreater(m.stat().st_size, 0, f"空资产文件: {m}")

    def test_explicit_empty_home_in_repo_does_not_bypass_missing_rubric(self):
        with tempfile.TemporaryDirectory() as td:
            empty_home = Path(td) / "empty"
            empty_home.mkdir()
            p = resolve_asset(empty_home, "rubric/rubric.v1.json")
            self.assertFalse(p.exists(), "显式传入空 --home 不得静默回退到仓库 rubric，避免破坏缺失校验测试")

    @pytest.mark.e2e
    def test_simulated_wheel_install_runs_standalone_without_repo_root(self):
        """模拟 wheel 独立安装态：tools 代码脱离源码仓，仅通过 share/ai-audit 资产与独立 AI_AUDIT_HOME 运行。"""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fake_prefix = root / "prefix"
            share = fake_prefix / "share" / "ai-audit"
            (share / "rubric" / "history").mkdir(parents=True)
            (share / "learning").mkdir(parents=True)
            (share / "templates").mkdir(parents=True)
            (share / "skills" / "ai-audit" / "references").mkdir(parents=True)
            for name in ("rubric.v1.json", "acceptance.v1.json"):
                shutil.copy2(HOME / "rubric" / name, share / "rubric" / name)
            for p in (HOME / "rubric" / "history").glob("*.json"):
                shutil.copy2(p, share / "rubric" / "history" / p.name)
            shutil.copy2(HOME / "learning" / "glossary.jsonl", share / "learning" / "glossary.jsonl")
            for p in (HOME / "templates").glob("*.md"):
                shutil.copy2(p, share / "templates" / p.name)
            shutil.copy2(HOME / "skills" / "ai-audit" / "SKILL.md", share / "skills" / "ai-audit" / "SKILL.md")
            for p in (HOME / "skills" / "ai-audit" / "references").glob("*.md"):
                shutil.copy2(p, share / "skills" / "ai-audit" / "references" / p.name)
            shutil.copy2(HOME / "AGENTS.md", share / "AGENTS.md")

            fake_sp = root / "site-packages"
            shutil.copytree(HOME / "tools", fake_sp / "tools")
            state_home = root / "user-ai-audit-home"
            proj = root / "proj"
            _write(proj / "app.py", "def run():\n    return 1\n")
            _write(proj / "README.md", "# Demo\n")

            code = (
                "import sys, os, json; from pathlib import Path; "
                f"sys.prefix = r'{fake_prefix}'; "
                f"os.environ['AI_AUDIT_HOME'] = r'{state_home}'; "
                f"sys.path.insert(0, r'{fake_sp / 'tools'}'); "
                "from auditlib import core_base, learn, cli, bridge_integrate, bridge_common; "
                "assert not core_base.IS_REPO_CHECKOUT, 'must detect standalone'; "
                f"assert core_base.ASSET_HOME == Path(r'{share}'); "
                f"assert core_base.DEFAULT_STATE_HOME == Path(r'{state_home}').resolve(); "
                "assert learn.lookup_term(core_base.DEFAULT_STATE_HOME, 'Git')['term']['id'] == 'T037'; "
                "sk = bridge_integrate.render_skill_text(); "
                "assert '\"-m ai_bridge\"' not in sk and '-m ai_bridge precheck' in sk, sk[:300]; "
                "adv = bridge_integrate._render_template_text((core_base.ASSET_HOME / 'skills/ai-audit/references/advanced.md').read_text(encoding='utf-8')); "
                "assert '\"-m auditkit\"' not in adv and '-m auditkit' in adv, adv[:300]; "
                "assert bridge_common.pick_python_interpreter() != ''; "
                f"assert cli.main(['precheck', '--target', r'{proj}', '--slug', 'st', '--human']) == 0; "
                "entry = Path(r'" + str(root / "finding.json") + "'); "
                "entry.write_text(json.dumps({'findings': [], 'anti_patterns': []}), encoding='utf-8'); "
                "assert cli.main(['findings', '--slug', 'st', '--entry', str(entry)]) == 0; "
                "gentry = Path(r'" + str(root / "term.json") + "'); "
                "gentry.write_text(json.dumps({'en': 'Custom Probe Term', 'zh': '测试词', 'ipa': '/test/', 'plain': '测试', 'technical': '测试', 'domain': '测试', 'purpose': '测试', 'scenarios': ['s'], 'status': 'common_practice', 'sources': ['https://example.org/spec']}), encoding='utf-8'); "
                "assert cli.main(['glossary', 'add', '--entry', str(gentry)]) == 0; "
                "assert learn.get_learning_path(core_base.DEFAULT_STATE_HOME)['total_terms'] == 68; "
            )
            proc = subprocess.run([sys.executable, "-c", code], cwd=str(root), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
            self.assertEqual(proc.returncode, 0, f"standalone wheel simulation failed:\n{proc.stdout}\n{proc.stderr}")
            self.assertIn("秒级体检", proc.stdout)
            self.assertTrue((state_home / "audits").is_dir())
            self.assertFalse((share / "audits").exists(), "绝不能污染只读 share/ai-audit 资产目录")


if __name__ == "__main__":
    unittest.main()
