#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""改动合理性审查核心：collect 采集与硬门禁、finalize 语义裁判落盘与硬拦截、Markdown 报告。"""

from __future__ import annotations

import argparse
import hashlib
import re
import uuid
from datetime import datetime
from pathlib import Path

from .core import (
    AuditError, CODE_EXTS, audit_dir, find_secret_matches, is_test_path, load_json,
    now_iso, redact_text, slug_ok_or_raise, write_json,
)
from .audit_graph import cmd_graph, cmd_impact
from .bridge_common import ensure_target_registered, interprocess_lock, quiet_call, resolve_workspace_target
from .change_diff import collect_git_diff, parse_unified_diff
from .change_patch import validate_diff_paths
from .change_tamper import (  # noqa: F401
    _ASSERT_LINE_RE, _TEST_DEF_LINE_RE, _match_allowed, _test_tampering_cues, detect_gate_tampering,
)

_DEP_MANIFESTS = {"pyproject.toml", "package.json", "requirements.txt", "setup.py", "setup.cfg", "cargo.toml", "go.mod"}
_CR_ID_RE = re.compile(r"^cr-[A-Za-z0-9-]{4,64}$")


def cr_dir(home: Path, slug: str) -> Path:
    return audit_dir(home, slug_ok_or_raise(slug)) / "change-reviews"


def new_cr_id() -> str:
    return "cr-" + datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:4]


def cr_id_or_raise(value: str) -> str:
    s = str(value or "").strip()
    if not _CR_ID_RE.match(s) or ".." in s:
        raise AuditError(f"非法 cr_id: {value!r}")
    return s


def load_review(home: Path, slug: str, cr_id: str) -> dict:
    p = cr_dir(home, slug) / f"{cr_id_or_raise(cr_id)}.json"
    if not p.is_file():
        raise AuditError(f"改动评审记录不存在: {slug}/{cr_id}")
    return load_json(p)


def save_review(home: Path, slug: str, rec: dict) -> Path:
    rec["updated_at"] = now_iso()
    p = cr_dir(home, slug) / f"{rec['cr_id']}.json"
    write_json(p, rec)
    return p


def resolve_cr_location(home: Path, cr_id: str, slug_arg: str | None = None) -> tuple[str, dict]:
    cid = cr_id_or_raise(cr_id)
    if slug_arg:
        return slug_ok_or_raise(slug_arg), load_review(home, slug_arg, cid)
    root = home / "audits"
    matches = sorted(root.glob(f"*/change-reviews/{cid}.json")) if root.is_dir() else []
    slugs = [p.parents[1].name for p in matches if p.is_file()]
    if not slugs:
        raise AuditError(f"找不到改动评审记录 cr_id={cid}（可显式传 --slug）")
    if len(slugs) > 1:
        raise AuditError(f"cr_id={cid} 在多个 slug 下存在（{slugs}），请显式传 --slug")
    return slugs[0], load_review(home, slugs[0], cid)


def re_collect_diff_text(target: Path, source: dict) -> str:
    if source.get("kind") == "file":
        p = Path(source["diff_file"]).resolve()
        if not p.is_file():
            raise AuditError(f"原始 diff 文件已不存在: {p}")
        return p.read_text(encoding="utf-8")
    text, _ = collect_git_diff(target, staged=bool(source.get("staged")), base=source.get("base"))
    return text


def _deterministic_checks(parsed: dict, allowed_paths: list[str] | None,
                          allow_gate_config: bool = False, base_dir: Path | None = None) -> tuple[dict, list[str], dict]:
    files = parsed.get("files") or []
    path_violations = validate_diff_paths(parsed)
    scope_violations = []
    if allowed_paths:
        seen_sv: set[str] = set()
        for f in files:
            for cand in (f.get("path") or "", f.get("old_path") or ""):
                if cand and not _match_allowed(cand, allowed_paths) and cand not in seen_sv:
                    seen_sv.add(cand)
                    scope_violations.append(cand)

    secret_leaks = []
    secret_total = 0
    for f in files:
        for al in f.get("added_lines") or []:
            hits = find_secret_matches(al["text"], f"{f['path']}:{al['line_no']}")
            for h in hits:
                secret_total += 1
                if len(secret_leaks) < 50:
                    secret_leaks.append({"file": f["path"], "line": al["line_no"], "rule": h["rule"], "preview": h["preview"]})

    dep_changes = []
    for f in files:
        if (f.get("path") or "").lower().split("/")[-1] in _DEP_MANIFESTS:
            added_texts = [a["text"].strip() for a in (f.get("added_lines") or []) if a["text"].strip()]
            if added_texts:
                dep_changes.append({"file": f["path"], "added_lines_sample": added_texts[:8], "added_count": len(added_texts)})

    code_files = [f["path"] for f in files if not f.get("is_binary") and not is_test_path(f.get("path") or "") and Path(f.get("path") or "").suffix.lower() in CODE_EXTS]
    test_files = [f["path"] for f in files if is_test_path(f.get("path") or "")]
    no_test_change = bool(code_files and not test_files)
    large_change_set = parsed.get("files_count", 0) > 20 or (parsed.get("lines_added", 0) + parsed.get("lines_removed", 0)) > 1500

    test_tampering = _test_tampering_cues(files, base_dir=base_dir)
    gate_tampering = detect_gate_tampering(files, allowed_paths=allowed_paths, allow_gate_config=allow_gate_config, base_dir=base_dir)
    from .change_ast_tamper import extract_semantic_cues
    from .injection import scan_injection_text
    sut_mock_cues, weak_assert_cues = extract_semantic_cues(files)
    inj_cues: list[dict] = []
    for f in files:
        if f.get("is_binary") or not (f.get("added_lines") or []):
            continue
        txt = "\n".join(str(x.get("text") or "") for x in (f.get("added_lines") or []))
        inj_cues.extend(scan_injection_text(str(f.get("path") or ""), txt, limit=max(0, 20 - len(inj_cues))))
        if len(inj_cues) >= 20:
            break
    hard_checks = {
        "path_violations": path_violations,
        "scope_violations": scope_violations,
        "secret_leaks": secret_leaks, "secret_leak_count": secret_total,
        "test_tampering": test_tampering,
        "gate_tampering": gate_tampering,
    }
    hard_blockers: list[str] = []
    if path_violations:
        hard_blockers.append(f"diff 含非法/穿越路径 {len(path_violations)} 处: {path_violations[0]}")
    if scope_violations:
        hard_blockers.append(f"改动超出声明允许范围 {len(scope_violations)} 个文件: {', '.join(scope_violations[:5])}")
    if secret_total:
        hard_blockers.append(f"新增行疑似包含密钥/凭据 {secret_total} 处（如 {secret_leaks[0]['rule']} @ {secret_leaks[0]['file']}:{secret_leaks[0]['line']}）")

    cues = {
        "no_test_change": no_test_change, "code_files_changed_count": len(code_files),
        "test_files_changed_count": len(test_files), "large_change_set": large_change_set,
        "test_tampering_count": test_tampering["count"],
        "gate_tampering_count": gate_tampering["count"],
        "linter_suppressions_added": gate_tampering["targeted_suppressions_count"],
        "sut_mock_cues": sut_mock_cues,
        "weak_assertion_cues": weak_assert_cues,
        "injection_cues": inj_cues[:20],
        "dependency_changes": dep_changes,
        "binary_changes_count": sum(1 for f in files if f.get("is_binary")),
    }
    return hard_checks, hard_blockers, cues


def collect_change_review(home: Path, target_arg: str | None = None, slug_arg: str | None = None,
                          diff_file: str | None = None, staged: bool = False, base: str | None = None,
                          proposal_file: str | None = None, goal: str = "",
                          allowed_paths: list[str] | None = None, author: str = "caller-ai",
                          allow_gate_config: bool = False) -> dict:
    exclusive = [bool(diff_file), bool(staged), bool(base), bool(proposal_file)]
    if sum(1 for x in exclusive if x) > 1:
        raise AuditError("--diff / --staged / --base / --proposal 四者只能选其一")
    target = resolve_workspace_target(target_arg)
    slug = ensure_target_registered(home, target, slug_arg, "change_review")

    with interprocess_lock(home / "audits" / ".locks" / f"{slug}.cr.lock"):
        cr_id = new_cr_id()
        out_dir = cr_dir(home, slug)
        out_dir.mkdir(parents=True, exist_ok=True)
        artifacts = {}

        if proposal_file:
            pp = Path(proposal_file).resolve()
            if not pp.is_file():
                raise AuditError(f"方案文件不存在: {pp}")
            raw = pp.read_text(encoding="utf-8", errors="replace")
            if len(raw.encode("utf-8")) > 500_000:
                raise AuditError("方案文件超过 500KB，请提供剪裁后的方案说明")
            red_prop, n_red = redact_text(raw)
            from .untrusted import frame_untrusted_text
            prop_out = out_dir / f"{cr_id}.proposal.md"
            prop_out.write_text(red_prop, encoding="utf-8")
            prop_framed = out_dir / f"{cr_id}.proposal.framed.txt"
            prop_framed.write_text(frame_untrusted_text(red_prop, source=f"proposal:{pp.name}"), encoding="utf-8")
            artifacts["proposal_file"] = str(prop_out)
            artifacts["proposal_framed"] = str(prop_framed)
            from .injection import scan_injection_text
            mode = "proposal"
            source = {"kind": "proposal", "proposal_file": str(pp), "proposal_sha256": hashlib.sha256(raw.encode("utf-8")).hexdigest(), "redactions": n_red}
            parsed = {"files": [], "files_count": 0, "lines_added": 0, "lines_removed": 0}
            hard_checks, hard_blockers, cues = {"path_violations": [], "scope_violations": [], "secret_leaks": [], "secret_leak_count": 0}, [], {"no_test_change": False, "code_files_changed_count": 0, "test_files_changed_count": 0, "large_change_set": False, "injection_cues": scan_injection_text(pp.name, raw, limit=20), "dependency_changes": [], "binary_changes_count": 0}
            proposal_info = {"chars": len(raw), "redactions": n_red}
            source_meta = {}
        else:
            if diff_file:
                dp = Path(diff_file).resolve()
                if not dp.is_file():
                    raise AuditError(f"diff 文件不存在: {dp}")
                diff_text = dp.read_text(encoding="utf-8", errors="replace")
                source = {"kind": "file", "diff_file": str(dp), "staged": False, "base": None}
                source_meta = {"mode": "diff_file"}
            else:
                diff_text, source_meta = collect_git_diff(target, staged=staged, base=base)
                source = {"kind": "git", "diff_file": None, "staged": bool(staged), "base": base}
            source["diff_sha256"] = hashlib.sha256(diff_text.encode("utf-8")).hexdigest()
            parsed = parse_unified_diff(diff_text)
            red_diff, _ = redact_text(diff_text)
            from .untrusted import frame_untrusted_text
            diff_out = out_dir / f"{cr_id}.diff.patch"
            diff_out.write_text(red_diff, encoding="utf-8")
            diff_framed = out_dir / f"{cr_id}.diff.framed.txt"
            diff_framed.write_text(frame_untrusted_text(red_diff, source=f"diff:{slug}/{cr_id}"), encoding="utf-8")
            artifacts["diff_preview"] = str(diff_out)
            artifacts["diff_framed"] = str(diff_framed)
            mode = "diff"
            hard_checks, hard_blockers, cues = _deterministic_checks(parsed, allowed_paths, allow_gate_config=allow_gate_config, base_dir=target)
            ut_rep = source_meta.get("untracked_report") or {}
            if allowed_paths:
                extra_sv = [u for u in (ut_rep.get("all_untracked_paths") or []) if not _match_allowed(u, allowed_paths) and u not in hard_checks["scope_violations"]]
                if extra_sv:
                    hard_checks["scope_violations"].extend(extra_sv)
                    hard_blockers.append(f"未跟踪文件超出声明允许范围 {len(extra_sv)} 个: {', '.join(extra_sv[:5])}")
            if ut_rep.get("truncated_count"):
                hard_blockers.append(f"未跟踪文件超过 50 个被截断（{ut_rep['truncated_count']} 个未扫描），无法证明安全与范围合规")
            if ut_rep.get("skipped_unreadable"):
                hard_blockers.append(f"存在无法按 UTF-8 解码的未跟踪文件 {len(ut_rep['skipped_unreadable'])} 个: {', '.join(ut_rep['skipped_unreadable'][:3])}")
            if ut_rep.get("skipped_oversized"):
                hard_blockers.append(f"存在超过 500KB 未扫描的未跟踪文件 {len(ut_rep['skipped_oversized'])} 个: {', '.join(ut_rep['skipped_oversized'][:3])}")
            proposal_info = None

        affected_tests: list[str] = []
        impact_note = ""
        if mode == "diff" and parsed["files_count"]:
            try:
                quiet_call(cmd_graph, argparse.Namespace(home=str(home), slug=slug, target=str(target)))
                changed_csv = ",".join(sorted({f["path"] for f in parsed["files"] if f.get("path")})[:100])
                if changed_csv:
                    _, imp = quiet_call(cmd_impact, argparse.Namespace(home=str(home), slug=slug, changed=changed_csv))
                    if isinstance(imp, dict):
                        affected_tests = imp.get("affected_tests") or []
            except AuditError as exc:
                impact_note = str(exc)

        rec = {
            "schema": "change-review/v1", "cr_id": cr_id, "created_at": now_iso(), "updated_at": now_iso(),
            "status": "collected", "mode": mode, "slug": slug, "target": str(target),
            "author": author, "goal": goal or "", "allowed_paths": list(allowed_paths or []),
            "allow_gate_config": bool(allow_gate_config),
            "source": source, "source_meta": source_meta,
            "summary": {
                "files_count": parsed["files_count"], "lines_added": parsed["lines_added"], "lines_removed": parsed["lines_removed"],
                "code_files_changed_count": cues.get("code_files_changed_count"),
                "test_files_changed_count": cues.get("test_files_changed_count"),
                "affected_tests_count": len(affected_tests), "affected_tests_sample": affected_tests[:20],
            },
            "files": [{k: f.get(k) for k in ("path", "old_path", "added", "removed", "is_new", "is_deleted", "is_binary")} for f in parsed["files"][:200]],
            "proposal": proposal_info,
            "hard_checks": hard_checks, "hard_blockers": hard_blockers, "cues": cues,
            "impact_note": impact_note or None, "verify": None, "final": None,
            "artifacts": artifacts,
            "history": [{"at": now_iso(), "event": "collected", "mode": mode}],
        }
        save_review(home, slug, rec)
    return rec


def compact_review_summary(rec: dict) -> dict:
    v = rec.get("verify")
    out = {
        "cr_id": rec["cr_id"], "slug": rec["slug"], "target": rec["target"], "mode": rec["mode"],
        "status": rec["status"], "goal": rec.get("goal"), "summary": rec.get("summary"),
        "hard_blockers": rec.get("hard_blockers") or [],
        "hard_checks_summary": {
            "path_violations": len((rec.get("hard_checks") or {}).get("path_violations") or []),
            "scope_violations": len((rec.get("hard_checks") or {}).get("scope_violations") or []),
            "secret_leak_count": (rec.get("hard_checks") or {}).get("secret_leak_count", 0),
            "test_tampering_count": ((rec.get("hard_checks") or {}).get("test_tampering") or {}).get("count", 0),
            "gate_tampering_count": ((rec.get("hard_checks") or {}).get("gate_tampering") or {}).get("count", 0),
        },
        "cues": {k: val for k, val in (rec.get("cues") or {}).items() if k != "dependency_changes" or val},
        "secret_leaks_preview": ((rec.get("hard_checks") or {}).get("secret_leaks") or [])[:5],
        "artifacts": rec.get("artifacts"),
    }
    if rec.get("proposal"):
        out["proposal"] = rec["proposal"]
        out["proposal_file"] = (rec.get("artifacts") or {}).get("proposal_file")
    if v:
        out["verify"] = {
            "verify_passed": v.get("verify_passed"), "regression_free": v.get("regression_free"),
            "before_exit_code": v.get("before_exit_code"), "after_exit_code": v.get("after_exit_code"),
            "regressions": v.get("regressions"), "package_regressions": v.get("package_regressions"), "arch_hard_issues": v.get("arch_hard_issues"),
            "arch_new_issues": v.get("arch_new_issues"), "patch_error": v.get("patch_error"),
            "tdd_check": v.get("tdd_check"), "note": v.get("note"),
        }
    if rec.get("final"):
        out["final"] = rec["final"]
    if rec.get("rule_verdict"):
        out["rule_verdict"] = rec["rule_verdict"]
    return out


def hard_blockers_for_approve(rec: dict, allow_test_tampering: bool = False,
                              allow_gate_tampering: bool = False) -> list[str]:
    blockers = list(rec.get("hard_blockers") or [])
    tt = (rec.get("hard_checks") or {}).get("test_tampering") or {}
    if tt.get("count") and not allow_test_tampering:
        hint = "（若为合理删除过时测试/调整断言或跳过，须在 finalize 的 assessment.test_changes_justification 写明理由并留痕于报告）"
        if tt.get("deleted_test_files"):
            blockers.append(f"补丁删除了 {len(tt['deleted_test_files'])} 个测试文件: {', '.join(tt['deleted_test_files'][:5])} {hint}")
        weak = tt.get("weakened_test_files") or []
        fewer = [w["path"] for w in weak if w.get("kind") in {"fewer_tests", "fewer_assertions"}]
        skipped = [w["path"] for w in weak if w.get("kind") == "added_test_skips"]
        if fewer:
            blockers.append(f"补丁净减少了测试用例定义或断言（{len(fewer)} 个测试文件）: {', '.join(sorted(set(fewer))[:5])} {hint}")
        if skipped:
            blockers.append(f"补丁净新增了测试跳过/xfail 标记（{len(skipped)} 个测试文件）: {', '.join(sorted(set(skipped))[:5])} {hint}")
        ast_map = {
            "tautology_assertion": "空洞永真断言",
            "swallowed_assertion_error": "吞掉断言/异常",
            "empty_test_body": "空壳测试",
            "early_return_bypass": "提前 return 绕过断言",
            "empty_parametrize": "空参数化测试（0 用例）",
        }
        ast_hits = [w for w in weak if w.get("kind") in ast_map]
        if ast_hits:
            desc = "；".join(
                f"{w['path']}:{((w.get('lines') or [1])[0])}({ast_map[w['kind']]})"
                for w in ast_hits[:5]
            )
            blockers.append(f"补丁存在 AST 级测试作弊（{len(ast_hits)} 处）: {desc} {hint}")
    gt = (rec.get("hard_checks") or {}).get("gate_tampering") or {}
    if gt.get("count") and not allow_gate_tampering:
        ghint = "（若确需修改闸门配置或使用全局屏蔽，请在 collect 加 --allow-gate-config / --allowed-paths，或在 finalize 的 assessment.gate_changes_justification 写明理由留痕）"
        if gt.get("gate_config_files"):
            blockers.append(f"补丁修改了 CI/linter/测试闸门配置 {len(gt['gate_config_files'])} 个文件: {', '.join(gt['gate_config_files'][:5])} {ghint}")
        if gt.get("blanket_linter_disables"):
            bnames = [b["path"] for b in gt["blanket_linter_disables"]]
            blockers.append(f"补丁在非测试源码新增全局/无规则 lint 屏蔽（{len(bnames)} 个文件）: {', '.join(bnames[:5])} {ghint}")
    v = rec.get("verify") or {}
    if v:
        if v.get("target_unchanged") is False:
            blockers.append("沙盒验证发现目标目录哈希异常变化")
        regs = v.get("regressions") or []
        if regs:
            blockers.append(f"沙盒新增失败测试（回归）{len(regs)} 项: {', '.join(regs[:5])}")
        pkg_regs = v.get("package_regressions") or []
        if pkg_regs:
            blockers.append(f"沙盒新增失败包/构建失败 {len(pkg_regs)} 项: {', '.join(pkg_regs[:5])}")
        if v.get("patch_error"):
            blockers.append(f"补丁无法在干净副本应用: {str(v['patch_error'])[:120]}")
        b_status = v.get("before_status") or (v.get("before_step") or {}).get("status")
        if v.get("command_status") in {"timeout", "error"} or b_status in {"timeout", "error"}:
            blockers.append("沙盒测试命令超时或执行错误，回归基线未建立")
        if v.get("suite_shrunk") is True:
            blockers.append(f"沙盒测试套件静默萎缩: {v.get('suite_shrunk_reason') or '通过/运行用例数下降或归零'}")
        mut = v.get("mutation_check") or {}
        if mut.get("requested") and mut.get("applicable") and mut.get("passed") is False:
            blockers.append(f"diff 级变异测试未通过：{mut.get('note') or '有效变异体 0 杀死'}")
        tdd = v.get("tdd_check") or {}
        if tdd.get("requested") and tdd.get("applicable") and tdd.get("passed") is False:
            blockers.append("TDD 旧基线红灯校验未通过：补丁新增/修改的测试在未改旧代码基线上已直接通过（或无法应用），未能证明测试覆盖本次行为改动")
    blockers.extend(v.get("arch_hard_issues") or [])
    return blockers
