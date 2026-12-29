#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自身缺口闭环（selfgap）回归测试：确定性核验、防自我放水、独立复核、受控任务单与关单门槛。

核心断言：selfgap 永不自动修改本仓库代码/规则/门禁；同上下文自审不能确认缺口；
关单必须凭「针对本仓库自身、已沙盒验证、独立复核」的改动评审记录。
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HOME = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HOME / "tools"))
sys.path.insert(0, str(HOME / "tests"))

from _cli_runner import run_cli_fast  # noqa: E402


def make_home(tmp: Path) -> Path:
    home = tmp / "home"
    (home / "rubric").mkdir(parents=True)
    shutil.copy(HOME / "rubric" / "rubric.v1.json", home / "rubric" / "rubric.v1.json")
    (home / "learning").mkdir(exist_ok=True)
    (home / "tools" / "auditlib").mkdir(parents=True)
    (home / "tools" / "auditlib" / "sample.py").write_text("def f():\n    return 1\n", encoding="utf-8")
    return home


def run_json(home: Path, *args: str, expect: int = 0):
    return json.loads(run_cli_fast(home, *args, expect=expect).stdout)


def write_entry(tmp: Path, doc: dict, name: str = "entry.json") -> Path:
    p = tmp / name
    p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    return p


def _sgap_disk_text(home: Path) -> str:
    d = home / "learning" / "selfgaps"
    if not d.is_dir():
        return ""
    return "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in d.glob("*.json") if p.is_file())


FIVE_Q = {
    "problem": "对 TS 项目无法用确定性工具取证函数级臃肿",
    "usage": "本轮审计中 3 个 TS 文件全部未覆盖",
    "impact_if_removed": "维持现状则非 Python 项目只能靠人工阅读",
    "simpler_alternative": "先在报告如实披露未覆盖，不新增工具",
    "cost": "新增解析器约 200 行 + 回归测试",
}


def base_entry(**over) -> dict:
    doc = {
        "kind": "tool_gap",
        "title": "函数级复杂度线索只覆盖 Python",
        "symptom": "对 TS 项目运行 deepchecks 时 function_complexity 无任何函数条目",
        "impact": "非 Python 项目的函数级臃肿无法用确定性工具取证",
        "evidence": ["tools/auditlib/sample.py"],
        "proposal": "增加 TS/JS 函数级复杂度启发式线索（只作线索、不计分）",
        "gate_impact": "none",
        "five_questions": FIVE_Q,
        "context": {"slug": "demo", "entry": "cli"},
    }
    doc.update(over)
    return doc


def review_entry(**over) -> dict:
    doc = {
        "reviewer": "independent-reviewer-01",
        "reviewer_context": "独立只读复核上下文，未继承作者结论",
        "scope": ["learning/selfgaps/<id>.json 全部字段", "evidence 指向的文件"],
        "verdict": "pass",
        "notes": "逐项核对证据存在、五问完整、未放宽门禁",
        "evidence": ["learning/selfgaps/<id>.json"],
        "independence_level": "same_model_independent_context",
    }
    doc.update(over)
    return doc


class SelfGapNoteTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.home = make_home(self.tmp)

    def tearDown(self):
        self._tmp.cleanup()

    def test_note_happy_path_persists_candidate_and_lists_it(self):
        out = run_json(self.home, "selfgap", "note", "--entry", str(write_entry(self.tmp, base_entry())),
                       "--author", "audit-agent")
        self.assertEqual(out["status"], "candidate")
        self.assertTrue(out["checks_passed"])
        self.assertTrue(out["persisted"])
        rec_file = self.home / "learning" / "selfgaps" / f"{out['id']}.json"
        self.assertTrue(rec_file.is_file())
        listed = run_json(self.home, "selfgap", "list")
        self.assertEqual(listed["count"], 1)
        self.assertEqual(listed["records"][0]["id"], out["id"])

    def test_note_rejects_missing_evidence_file(self):
        doc = base_entry(evidence=["tools/auditlib/not_exists.py"])
        out = run_json(self.home, "selfgap", "note", "--entry", str(write_entry(self.tmp, doc)), expect=1)
        self.assertEqual(out["status"], "rejected")
        self.assertTrue(any("不存在" in e for e in out["errors"]), out["errors"])

    def test_note_rejects_gate_loosening(self):
        doc = base_entry(gate_impact="loosen")
        out = run_json(self.home, "selfgap", "note", "--entry", str(write_entry(self.tmp, doc)), expect=1)
        self.assertEqual(out["status"], "rejected")
        self.assertTrue(any("loosen" in e for e in out["errors"]), out["errors"])

    def test_note_rejects_missing_five_questions(self):
        doc = base_entry()
        doc.pop("five_questions")
        out = run_json(self.home, "selfgap", "note", "--entry", str(write_entry(self.tmp, doc)), expect=1)
        self.assertEqual(out["status"], "rejected")
        self.assertTrue(any("五问" in e for e in out["errors"]), out["errors"])

    def test_note_rejects_absolute_path_leak(self):
        doc = base_entry(symptom="在 C:\\Users\\someone\\secret-project 里复现")
        out = run_json(self.home, "selfgap", "note", "--entry", str(write_entry(self.tmp, doc)), expect=1)
        self.assertEqual(out["status"], "rejected")
        self.assertFalse(out["persisted"])  # 私有绝对路径与密钥一样原文不落盘
        self.assertTrue(any("绝对路径" in e for e in out["errors"]), out["errors"])
        self.assertNotIn("secret-project", _sgap_disk_text(self.home))

    def test_note_rejects_duplicate_title(self):
        run_json(self.home, "selfgap", "note", "--entry", str(write_entry(self.tmp, base_entry())))
        out = run_json(self.home, "selfgap", "note", "--entry", str(write_entry(self.tmp, base_entry())), expect=1)
        self.assertEqual(out["status"], "rejected")
        self.assertTrue(any("重复" in e for e in out["errors"]), out["errors"])

    def test_note_with_secret_is_not_persisted(self):
        doc = base_entry(symptom="复现时打印了 sk-" + "a" * 30)
        out = run_json(self.home, "selfgap", "note", "--entry", str(write_entry(self.tmp, doc)), expect=1)
        self.assertFalse(out["persisted"])
        self.assertFalse((self.home / "learning" / "selfgaps").exists() and
                         any((self.home / "learning" / "selfgaps").iterdir()))


class SelfGapReviewAndPromoteTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.home = make_home(self.tmp)
        self.gid = run_json(self.home, "selfgap", "note",
                            "--entry", str(write_entry(self.tmp, base_entry())), "--author", "audit-agent")["id"]

    def tearDown(self):
        self._tmp.cleanup()

    def _review(self, doc: dict, expect: int = 0):
        return run_json(self.home, "selfgap", "review", "--id", self.gid,
                        "--entry", str(write_entry(self.tmp, doc, "review.json")), expect=expect)

    def test_promote_blocked_before_independent_review(self):
        out = run_json(self.home, "selfgap", "promote", "--id", self.gid, expect=1)
        self.assertFalse(out["promoted"])
        self.assertTrue(any("独立复核" in b for b in out["blockers"]), out["blockers"])

    def test_self_review_cannot_accept_gap(self):
        proc = run_cli_fast(self.home, "selfgap", "review", "--id", self.gid,
                            "--entry", str(write_entry(self.tmp, review_entry(independence_level="self_same_context"),
                                                       "review.json")), expect=2)
        self.assertIn("self_same_context", proc.stderr)

    def test_reviewer_cannot_be_author(self):
        proc = run_cli_fast(self.home, "selfgap", "review", "--id", self.gid,
                            "--entry", str(write_entry(self.tmp, review_entry(reviewer="audit-agent"),
                                                       "review.json")), expect=2)
        self.assertIn("评审人不能是作者本人", proc.stderr)

    def test_reject_requires_findings(self):
        proc = run_cli_fast(self.home, "selfgap", "review", "--id", self.gid,
                            "--entry", str(write_entry(self.tmp, review_entry(verdict="reject"), "review.json")),
                            expect=2)
        self.assertIn("findings_found", proc.stderr)

    def test_independent_review_then_promote_writes_task_only(self):
        rubric_before = (self.home / "rubric" / "rubric.v1.json").read_bytes()
        tools_before = sorted(p.name for p in (self.home / "tools" / "auditlib").iterdir())
        rv = self._review(review_entry())
        self.assertEqual(rv["status"], "accepted")
        self.assertEqual(rv["independence_level"], "same_model_independent_context")

        out = run_json(self.home, "selfgap", "promote", "--id", self.gid)
        self.assertTrue(out["promoted"])
        self.assertFalse(out["auto_apply"])
        self.assertTrue(out["requires_user_authorization"])
        task = json.loads(Path(out["task_file"]).read_text(encoding="utf-8"))
        self.assertFalse(task["auto_apply"])
        self.assertTrue(task["requires_user_authorization"])
        self.assertTrue(any("不得放宽" in g for g in task["required_gates"]))
        # 关键：selfgap 不改动任何规则/代码文件
        self.assertEqual((self.home / "rubric" / "rubric.v1.json").read_bytes(), rubric_before)
        self.assertEqual(sorted(p.name for p in (self.home / "tools" / "auditlib").iterdir()), tools_before)

    def test_manual_reject_needs_reason_and_is_terminal(self):
        out = run_json(self.home, "selfgap", "reject", "--id", self.gid, "--reason", "维持现状：更简单替代已足够")
        self.assertEqual(out["status"], "rejected")
        proc = run_cli_fast(self.home, "selfgap", "review", "--id", self.gid,
                            "--entry", str(write_entry(self.tmp, review_entry(), "review.json")), expect=2)
        self.assertIn("candidate", proc.stderr)


class SelfGapResolveTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.home = make_home(self.tmp)
        self.gid = run_json(self.home, "selfgap", "note",
                            "--entry", str(write_entry(self.tmp, base_entry())), "--author", "audit-agent")["id"]
        run_json(self.home, "selfgap", "review", "--id", self.gid,
                 "--entry", str(write_entry(self.tmp, review_entry(), "review.json")))
        run_json(self.home, "selfgap", "promote", "--id", self.gid)

    def tearDown(self):
        self._tmp.cleanup()

    def _write_cr(self, slug: str, cr_id: str, target: Path, *, verdict="approve", independent=True,
                  ran_after=True, regression_free=True, sandbox_deleted=True,
                  basis="diff_plus_sandbox", verified_by_tests=True, status="finalized", mode="diff"):
        d = self.home / "audits" / slug / "change-reviews"
        d.mkdir(parents=True, exist_ok=True)
        rec = {
            "cr_id": cr_id, "slug": slug, "target": str(target), "mode": mode, "status": status,
            "author": "audit-agent",
            "verify": {"ran_after": ran_after, "regression_free": regression_free,
                       "target_unchanged": True, "sandbox_deleted": sandbox_deleted},
            "final": {"verdict": verdict, "reviewer": "independent-reviewer-01",
                      "independent_review": independent, "basis": basis, "verified_by_tests": verified_by_tests},
            "artifacts": {"report_md": str(d / f"{cr_id}.md")},
        }
        (d / f"{cr_id}.json").write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")

    def test_resolve_requires_change_review_of_this_repo(self):
        other = self.tmp / "other-project"
        other.mkdir()
        self._write_cr("other", "cr-20260101-000000-aaaa", other)
        out = run_json(self.home, "selfgap", "resolve", "--id", self.gid, "--cr-id", "cr-20260101-000000-aaaa",
                       expect=1)
        self.assertFalse(out["resolved"])
        self.assertTrue(any("不是本仓库自身" in b for b in out["blockers"]), out["blockers"])

    def test_resolve_blocked_without_sandbox_or_independent_review(self):
        self._write_cr("self", "cr-20260101-000001-bbbb", self.home, ran_after=False)
        out = run_json(self.home, "selfgap", "resolve", "--id", self.gid, "--cr-id", "cr-20260101-000001-bbbb",
                       "--slug", "self", expect=1)
        self.assertTrue(any("沙盒" in b for b in out["blockers"]), out["blockers"])

        self._write_cr("self2", "cr-20260101-000002-cccc", self.home, independent=False)
        out2 = run_json(self.home, "selfgap", "resolve", "--id", self.gid, "--cr-id", "cr-20260101-000002-cccc",
                        "--slug", "self2", expect=1)
        self.assertTrue(any("独立复核" in b for b in out2["blockers"]), out2["blockers"])

    def test_resolve_succeeds_with_verified_self_change_review(self):
        self._write_cr("self3", "cr-20260101-000003-dddd", self.home)
        out = run_json(self.home, "selfgap", "resolve", "--id", self.gid, "--cr-id", "cr-20260101-000003-dddd",
                       "--slug", "self3")
        self.assertTrue(out["resolved"])
        self.assertEqual(out["status"], "resolved")
        rec = json.loads((self.home / "learning" / "selfgaps" / f"{self.gid}.json").read_text(encoding="utf-8"))
        self.assertEqual(rec["resolution"]["cr_id"], "cr-20260101-000003-dddd")


class SelfGapScanTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.home = make_home(self.tmp)
        adir = self.home / "audits" / "demo"
        adir.mkdir(parents=True)
        (adir / "scores.json").write_text(json.dumps({
            "completeness": {"status": "incomplete", "reasons": ["存在 2 个未检查的工程检查项"]},
            "unverified": {"dimension_items": [{"dimension": "d", "item": "i"}], "output_criteria": []},
            "single_pass": {"passed": False, "reasons": ["必评深水项未评：arch-cohesion"]},
            "evidence_quality": {"diluted_item_count": 1},
        }, ensure_ascii=False), encoding="utf-8")
        (adir / "deepchecks.json").write_text(json.dumps({
            "modules": {"function_complexity": {"non_python_code_files_not_covered": 3,
                                                "unreadable_or_oversize_count": 1, "syntax_error_count": 0}},
            "documented_commands": [{"command": "python -m pytest -q"}],
        }, ensure_ascii=False), encoding="utf-8")
        (adir / "scan.json").write_text(json.dumps({"skipped_generated_files": 5}, ensure_ascii=False), encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def test_scan_is_read_only_advisory_and_never_touches_target(self):
        target = self.tmp / "target-project"
        target.mkdir()
        sentinel = target / "keep.txt"
        sentinel.write_text("unchanged", encoding="utf-8")

        out = run_json(self.home, "selfgap", "scan", "--slug", "demo")
        self.assertTrue(out["advisory_only"])
        self.assertFalse(out["affects_scores"])
        self.assertFalse(out["affects_gate"])
        self.assertEqual(out["gate_effect"], "none")
        self.assertGreaterEqual(out["cue_count"], 5)
        kinds = {c["kind_suggested"] for c in out["cues"]}
        self.assertIn("tool_gap", kinds)
        self.assertIn("process_gap", kinds)
        self.assertTrue((self.home / "audits" / "demo" / "selfgap-cues.json").is_file())
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "unchanged")
        self.assertEqual(sorted(p.name for p in target.iterdir()), ["keep.txt"])

    def test_scan_requires_existing_archive(self):
        proc = run_cli_fast(self.home, "selfgap", "scan", "--slug", "nope", expect=2)
        self.assertIn("审计档案不存在", proc.stderr)


if __name__ == "__main__":
    unittest.main()
