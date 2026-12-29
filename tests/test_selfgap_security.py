#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""selfgap 安全与门禁对抗回归测试：覆盖独立复核发现的 P1/P2 缺口与防绕过边界。

重点断言：
- proposal 模式改动评审（即使真实 finalize approve）绝不能给未实施改动的缺口关单；
- 密钥与私有绝对路径在 author / review 全字段 / reject reason / 报错输出中一律不落盘、不回显；
- 手改 fields 触发 gap_hash 拦截；同一 cr_id 不可跨缺口重复消费。
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

HOME = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HOME / "tools"))
sys.path.insert(0, str(HOME / "tests"))

import make_dist  # noqa: E402
from auditlib.change_finalize import finalize_change_review  # noqa: E402
from auditlib.change_review_core import collect_change_review  # noqa: E402

from _cli_runner import run_cli_fast  # noqa: E402
from test_selfgap import base_entry, make_home, review_entry, run_json, write_entry  # noqa: E402

FAKE_SECRET = "sk-" + "9f8e7d6c5b" * 4


def _all_text_under(root: Path) -> str:
    if not root.exists():
        return ""
    out = []
    for p in root.rglob("*"):
        if p.is_file():
            out.append(p.read_text(encoding="utf-8", errors="replace"))
    return "\n".join(out)


def _promoted_gap(home: Path, tmp: Path, title_suffix: str) -> str:
    gid = run_json(home, "selfgap", "note",
                   "--entry", str(write_entry(tmp, base_entry(title=base_entry()["title"] + title_suffix), f"e-{title_suffix}.json")),
                   "--author", "audit-agent")["id"]
    run_json(home, "selfgap", "review", "--id", gid,
             "--entry", str(write_entry(tmp, review_entry(), f"r-{title_suffix}.json")))
    run_json(home, "selfgap", "promote", "--id", gid)
    return gid


def _write_diff_cr(home: Path, slug: str, cr_id: str, *, mode="diff", status="finalized",
                   basis="diff_plus_sandbox", verified_by_tests=True, sandbox_deleted=True):
    d = home / "audits" / slug / "change-reviews"
    d.mkdir(parents=True, exist_ok=True)
    rec = {
        "cr_id": cr_id, "slug": slug, "target": str(home), "mode": mode, "status": status,
        "author": "audit-agent",
        "verify": {"ran_after": True, "regression_free": True, "target_unchanged": True,
                   "sandbox_deleted": sandbox_deleted},
        "final": {"verdict": "approve", "reviewer": "independent-reviewer-01",
                  "independent_review": True, "basis": basis, "verified_by_tests": verified_by_tests},
        "artifacts": {"report_md": str(d / f"{cr_id}.md")},
    }
    (d / f"{cr_id}.json").write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")


class ResolveHardeningTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.home = make_home(self.tmp)
        self.gid = _promoted_gap(self.home, self.tmp, "-r1")

    def tearDown(self):
        self._tmp.cleanup()

    def test_resolve_rejects_real_proposal_approve_via_collect_and_finalize(self):
        # 用真实 collect + finalize 跑一条 proposal 评审：目标为本仓库、非作者复核、verdict=approve
        prop = self.tmp / "proposal.md"
        prop.write_text("# 只改方案不动代码\n建议优化复杂度线索，不修改任何文件。\n", encoding="utf-8")
        collected = collect_change_review(self.home, target_arg=str(self.home), slug_arg="self-cr",
                                          proposal_file=str(prop), goal="测试 proposal 不可关单",
                                          allowed_paths=None, author="audit-agent")
        cr_id = collected["cr_id"]
        finalize_change_review(
            self.home, "self-cr", cr_id, "approve",
            {"notes": "方案本身合理（仅方案层面），未改代码", "findings": []},
            reviewer_arg="independent-reviewer-01",
        )
        saved_cr = json.loads((self.home / "audits" / "self-cr" / "change-reviews" / f"{cr_id}.json").read_text(encoding="utf-8"))
        self.assertEqual(saved_cr["final"]["verdict"], "approve")
        self.assertEqual(saved_cr["final"]["basis"], "proposal_only")
        self.assertEqual(saved_cr["status"], "finalized")

        out = run_json(self.home, "selfgap", "resolve", "--id", self.gid, "--cr-id", cr_id,
                       "--slug", "self-cr", expect=1)
        self.assertFalse(out["resolved"])
        self.assertTrue(any("proposal" in b and "非 diff" in b for b in out["blockers"]), out["blockers"])
        rec = json.loads((self.home / "learning" / "selfgaps" / f"{self.gid}.json").read_text(encoding="utf-8"))
        self.assertEqual(rec["status"], "promoted")

    def test_resolve_rejects_static_only_unverified_status_and_sandbox_flags(self):
        cases = [
            ("static", {"basis": "diff_static_only", "verified_by_tests": False}, "diff_plus_sandbox"),
            ("untested", {"verified_by_tests": False}, "verified_by_tests"),
            ("notfin", {"status": "collected"}, "finalized"),
            ("nodelete", {"sandbox_deleted": False}, "sandbox_deleted"),
        ]
        for tag, kw, needle in cases:
            cr_id = f"cr-20260101-000010-{tag}"
            _write_diff_cr(self.home, f"s-{tag}", cr_id, **kw)
            out = run_json(self.home, "selfgap", "resolve", "--id", self.gid, "--cr-id", cr_id,
                           "--slug", f"s-{tag}", expect=1)
            self.assertFalse(out["resolved"], tag)
            self.assertTrue(any(needle in b for b in out["blockers"]), (tag, out["blockers"]))

    def test_resolve_rejects_reusing_cr_id_for_different_gaps(self):
        gid2 = _promoted_gap(self.home, self.tmp, "-r2")
        _write_diff_cr(self.home, "shared", "cr-20260101-000020-aaaa")
        first = run_json(self.home, "selfgap", "resolve", "--id", self.gid,
                         "--cr-id", "cr-20260101-000020-aaaa")
        self.assertTrue(first["resolved"])
        second = run_json(self.home, "selfgap", "resolve", "--id", gid2,
                          "--cr-id", "cr-20260101-000020-aaaa", expect=1)
        self.assertFalse(second["resolved"])
        self.assertTrue(any("重复复用" in b for b in second["blockers"]), second["blockers"])


class SecretAndPrivacyTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.home = make_home(self.tmp)
        self.gid = run_json(self.home, "selfgap", "note",
                            "--entry", str(write_entry(self.tmp, base_entry())), "--author", "audit-agent")["id"]

    def tearDown(self):
        self._tmp.cleanup()

    def test_review_secret_in_any_free_text_never_written_to_record_or_ledger(self):
        for field, val in (
            ("notes", f"复现令牌 token={FAKE_SECRET}"),
            ("reviewer_context", f"上下文包含 {FAKE_SECRET}"),
            ("scope", [f"文件 {FAKE_SECRET}.py"]),
            ("evidence", [f"证据 {FAKE_SECRET}"]),
            ("findings_found", [f"发现密钥 {FAKE_SECRET}"]),
            ("reviewer", f"reviewer-{FAKE_SECRET}"),
        ):
            doc = review_entry(**{field: val})
            proc = run_cli_fast(self.home, "selfgap", "review", "--id", self.gid,
                                "--entry", str(write_entry(self.tmp, doc, "rv.json")), expect=2)
            self.assertNotIn(FAKE_SECRET, proc.stdout + proc.stderr, f"{field} 错误输出回显了密钥")
            self.assertNotIn(FAKE_SECRET, _all_text_under(self.home / "learning"), f"{field} 密钥被写入磁盘")
        rec = json.loads((self.home / "learning" / "selfgaps" / f"{self.gid}.json").read_text(encoding="utf-8"))
        self.assertEqual(rec["status"], "candidate")
        self.assertEqual(rec["reviews"], [])

    def test_review_private_abs_path_rejected_not_persisted(self):
        for marker, bad in (("uniqueprivproj", "在 C:\\Users\\uniqueprivproj\\proj 复现"),
                            ("uniquenas999", "路径 \\\\uniquenas999\\share\\p"),
                            ("uniquehomedir", "位于 ~/uniquehomedir/a")):
            proc = run_cli_fast(self.home, "selfgap", "review", "--id", self.gid,
                                "--entry", str(write_entry(self.tmp, review_entry(notes=bad), "rv.json")), expect=2)
            self.assertIn("绝对路径", proc.stderr)
            self.assertNotIn(marker, _all_text_under(self.home / "learning"), bad)

    def test_note_author_secret_rejected_and_not_persisted(self):
        proc = run_cli_fast(self.home, "selfgap", "note",
                            "--entry", str(write_entry(self.tmp, base_entry(), "ea.json")),
                            "--author", f"agent-{FAKE_SECRET}", expect=2)
        self.assertNotIn(FAKE_SECRET, proc.stdout + proc.stderr)
        self.assertNotIn(FAKE_SECRET, _all_text_under(self.home / "learning"))

    def test_note_missing_evidence_path_with_secret_not_echoed_or_persisted(self):
        doc = base_entry(evidence=[f"tools/auditlib/missing-{FAKE_SECRET}.py"])
        proc = run_cli_fast(self.home, "selfgap", "note",
                            "--entry", str(write_entry(self.tmp, doc, "ep.json")), expect=1)
        self.assertNotIn(FAKE_SECRET, proc.stdout + proc.stderr)
        self.assertNotIn(FAKE_SECRET, _all_text_under(self.home / "learning"))

    def test_reject_reason_secret_rejected_and_state_unchanged(self):
        run_cli_fast(self.home, "selfgap", "reject", "--id", self.gid,
                     "--reason", f"维持现状 {FAKE_SECRET}", expect=2)
        self.assertNotIn(FAKE_SECRET, _all_text_under(self.home / "learning"))
        rec = json.loads((self.home / "learning" / "selfgaps" / f"{self.gid}.json").read_text(encoding="utf-8"))
        self.assertEqual(rec["status"], "candidate")

    def test_private_path_variants_rejected_but_urls_and_times_allowed(self):
        for i, bad in enumerate(("/etc/passwd", "~/private/token-file", "\\\\winshare\\team\\f", "D：\\work\\x")):
            doc = base_entry(title=f"含私有路径测试 {i}", symptom=f"复现目录：{bad}")
            out = run_json(self.home, "selfgap", "note", "--entry", str(write_entry(self.tmp, doc, f"b{i}.json")), expect=1)
            self.assertFalse(out["persisted"], (bad, out))
            self.assertTrue(any("绝对路径" in e for e in out["errors"]), (bad, out["errors"]))
        self.assertNotIn("winshare", _all_text_under(self.home / "learning"))

        ok = base_entry(title="正常时间与 URL 不应误判", symptom="10:30 复现；参考 https://example.com/a/b 与 sftp://host/x")
        out2 = run_json(self.home, "selfgap", "note", "--entry", str(write_entry(self.tmp, ok, "ok.json")), expect=0)
        self.assertEqual(out2["status"], "candidate")

    def test_backslash_regex_and_windows_relative_path_not_false_positive_as_unc(self):
        # 防 json.dumps 转义误判：正则 \d+\w+ 与 Windows 相对路径 tools\auditlib\... 均不是 UNC 绝对路径
        doc = base_entry(title="反斜杠正则与相对路径不误判测试",
                         symptom=r"正则 \d+\w+ 匹配失败；Windows 相对路径 tools\auditlib\selfgap_base.py")
        out = run_json(self.home, "selfgap", "note", "--entry", str(write_entry(self.tmp, doc, "rx.json")), expect=0)
        self.assertEqual(out["status"], "candidate")

        rv = run_json(self.home, "selfgap", "review", "--id", self.gid, "--entry", str(write_entry(
            self.tmp, review_entry(notes=r"已核对正则 \d+\w+ 与 tools\auditlib\selfgap_base.py"), "rxr.json")))
        self.assertEqual(rv["status"], "accepted")


class TamperAndLifecycleTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.home = make_home(self.tmp)
        self.gid = run_json(self.home, "selfgap", "note",
                            "--entry", str(write_entry(self.tmp, base_entry())), "--author", "audit-agent")["id"]

    def tearDown(self):
        self._tmp.cleanup()

    def _read_rec(self):
        return json.loads((self.home / "learning" / "selfgaps" / f"{self.gid}.json").read_text(encoding="utf-8"))

    def _save_rec(self, rec):
        (self.home / "learning" / "selfgaps" / f"{self.gid}.json").write_text(
            json.dumps(rec, ensure_ascii=False), encoding="utf-8")

    def test_tamper_after_note_blocks_review_until_recheck(self):
        rec = self._read_rec()
        rec["fields"]["proposal"] = "手改后的方案（未经核验）"
        self._save_rec(rec)
        proc = run_cli_fast(self.home, "selfgap", "review", "--id", self.gid,
                            "--entry", str(write_entry(self.tmp, review_entry(), "r.json")), expect=2)
        self.assertIn("gap_hash", proc.stderr)

        # candidate 状态显式 check 会重新核验新哈希（若内容仍合规则放行，但原核验哈希已更新）
        out = run_json(self.home, "selfgap", "check", "--id", self.gid)
        self.assertTrue(out["checks_passed"])
        rv = run_json(self.home, "selfgap", "review", "--id", self.gid,
                      "--entry", str(write_entry(self.tmp, review_entry(), "r2.json")))
        self.assertEqual(rv["status"], "accepted")

    def test_tamper_after_review_blocks_promote_and_writes_no_task(self):
        run_json(self.home, "selfgap", "review", "--id", self.gid,
                 "--entry", str(write_entry(self.tmp, review_entry(), "r.json")))
        rec = self._read_rec()
        rec["fields"]["proposal"] = "复核通过后被偷偷改大的方案"
        self._save_rec(rec)
        out = run_json(self.home, "selfgap", "promote", "--id", self.gid, expect=1)
        self.assertFalse(out["promoted"])
        self.assertTrue(any("gap_hash" in b for b in out["blockers"]), out["blockers"])
        self.assertFalse((self.home / "learning" / "selfgaps" / f"{self.gid}.task.json").exists())
        self.assertEqual(self._read_rec()["status"], "accepted")

    def test_review_reject_is_terminal_and_forged_author_blocked(self):
        # 伪造 author 拦截（对 candidate）
        proc = run_cli_fast(self.home, "selfgap", "review", "--id", self.gid,
                            "--entry", str(write_entry(self.tmp, review_entry(author="fake-author"), "ra.json")), expect=2)
        self.assertIn("author", proc.stderr)

        rv = run_json(self.home, "selfgap", "review", "--id", self.gid,
                      "--entry", str(write_entry(self.tmp, review_entry(
                          verdict="reject", findings_found=["证据不足以证明是自身缺口"]), "rr.json")))
        self.assertEqual(rv["status"], "rejected")
        run_cli_fast(self.home, "selfgap", "review", "--id", self.gid,
                     "--entry", str(write_entry(self.tmp, review_entry(), "r3.json")), expect=2)
        run_json(self.home, "selfgap", "promote", "--id", self.gid, expect=1)
        run_cli_fast(self.home, "selfgap", "resolve", "--id", self.gid,
                     "--cr-id", "cr-20260101-000000-xxxx", expect=2)

    def test_reviews_jsonl_is_true_append_and_lock_file_not_listed_as_gap(self):
        rv1 = run_json(self.home, "selfgap", "review", "--id", self.gid,
                       "--entry", str(write_entry(self.tmp, review_entry(), "r1.json")))
        self.assertEqual(rv1["verdict"], "pass")
        p = self.home / "learning" / "selfgaps" / "reviews.jsonl"
        first_bytes = p.read_bytes()

        gid2 = run_json(self.home, "selfgap", "note",
                        "--entry", str(write_entry(self.tmp, base_entry(title="第二条独立缺口标题"), "e2.json")))["id"]
        run_json(self.home, "selfgap", "review", "--id", gid2,
                 "--entry", str(write_entry(self.tmp, review_entry(
                     verdict="reject", findings_found=["非真实缺口"]), "r2.json")))
        after = p.read_bytes()
        self.assertTrue(after.startswith(first_bytes))  # 追加而非重写既有内容
        lines = [json.loads(x) for x in after.decode("utf-8").splitlines() if x.strip()]
        self.assertEqual(len(lines), 2)
        self.assertEqual(run_json(self.home, "selfgap", "list")["count"], 2)


class CliAndDistTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.home = make_home(self.tmp)

    def tearDown(self):
        self._tmp.cleanup()

    def test_explicit_cli_slug_and_surface_override_entry_context(self):
        doc = base_entry(context={"slug": "from-file", "entry": "cli"})
        out = run_json(self.home, "selfgap", "note", "--entry", str(write_entry(self.tmp, doc)),
                       "--slug", "from-flag", "--surface", "skill")
        rec = run_json(self.home, "selfgap", "show", "--id", out["id"])
        self.assertEqual(rec["fields"]["context"]["slug"], "from-flag")
        self.assertEqual(rec["fields"]["context"]["entry"], "skill")

    def test_scan_tolerates_unknown_string_counts_without_crash(self):
        adir = self.home / "audits" / "demo"
        adir.mkdir(parents=True)
        (adir / "scores.json").write_text(json.dumps({"evidence_quality": {"diluted_item_count": "unknown"}}), encoding="utf-8")
        (adir / "deepchecks.json").write_text(json.dumps({
            "modules": {"function_complexity": {"non_python_code_files_not_covered": "unknown",
                                                "unreadable_or_oversize_count": None, "syntax_error_count": "N/A"}},
        }), encoding="utf-8")
        (adir / "scan.json").write_text(json.dumps({"skipped_generated_files": "unknown"}), encoding="utf-8")
        out = run_json(self.home, "selfgap", "scan", "--slug", "demo")
        self.assertTrue(out["advisory_only"])

    def test_make_dist_excludes_selfgap_runtime_records(self):
        (self.tmp / "learning" / "selfgaps").mkdir(parents=True)
        (self.tmp / "learning" / "selfgaps" / "SG-1.json").write_text("{}", encoding="utf-8")
        (self.tmp / "learning" / "glossary.jsonl").write_text("{}\n", encoding="utf-8")
        rels = {r.as_posix() for r in make_dist.iter_dist_files(self.tmp)}
        self.assertIn("learning/glossary.jsonl", rels)
        self.assertFalse(any("selfgaps" in r for r in rels), rels)


if __name__ == "__main__":
    unittest.main()
