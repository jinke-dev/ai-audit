#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""改动沙盒回归：在系统临时目录 before（未改）与 after（打补丁）两份副本跑测试，对比新增失败、静默萎缩、架构冲击与可选变异测试。"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from .change_diff import parse_unified_diff
from .change_mutate import run_diff_mutation_check
from .change_patch import apply_unified_diff_to_tree
from .change_review_core import cr_dir, load_review, re_collect_diff_text, save_review
from .change_tamper import run_tdd_baseline_check
from .change_test_results import combine_step_result, xml_fingerprints
from .change_verify_helpers import (
    _arch_metrics, _baseline_label, _prepare_baselines, _rmtree_force, _split_command,
)
from .core import AuditError, now_iso, redact_text, safe_subprocess_env, walk_and_hash


def _exec_cmd(argv: list[str], cwd: Path, timeout: int) -> dict:
    t0 = time.time()
    run_argv = list(argv)
    if run_argv and os.name == "nt":
        resolved = shutil.which(run_argv[0])
        if resolved:
            run_argv[0] = resolved
    env = safe_subprocess_env()
    base = {"command_run": run_argv}
    try:
        proc = subprocess.run(run_argv, cwd=str(cwd), capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=timeout, env=env)
        full_out = (proc.stdout or "") + "\n" + (proc.stderr or "")
        out_t, _ = redact_text((proc.stdout or "")[-1500:])
        err_t, _ = redact_text((proc.stderr or "")[-1500:])
        return {**base, "status": "passed" if proc.returncode == 0 else "failed", "exit_code": proc.returncode,
                "duration_ms": int((time.time() - t0) * 1000), "stdout_tail": out_t, "stderr_tail": err_t,
                "_full_text": full_out}
    except subprocess.TimeoutExpired:
        return {**base, "status": "timeout", "exit_code": None, "duration_ms": int((time.time() - t0) * 1000),
                "stdout_tail": "", "stderr_tail": f"超时（>{timeout}s）", "_full_text": ""}
    except (FileNotFoundError, OSError) as exc:
        return {**base, "status": "error", "exit_code": None, "duration_ms": int((time.time() - t0) * 1000),
                "stdout_tail": "", "stderr_tail": str(exc), "_full_text": ""}


def _run_and_measure(argv: list[str], root: Path, timeout: int) -> tuple[dict, dict]:
    fp_before = xml_fingerprints(root)
    step = _exec_cmd(argv, root, timeout)
    res = combine_step_result(step["_full_text"], step.get("exit_code"), root, fp_before)
    step["test_formats"] = res["formats"]
    return step, res


def _detect_suite_shrink(b_step: dict, a_step: dict, b_res: dict, a_res: dict) -> tuple[bool, str | None]:
    b_pass, a_pass = b_res.get("passed_count"), a_res.get("passed_count")
    b_fail = b_res.get("fail_count")
    b_jtot, a_jtot = b_res.get("junit_total"), a_res.get("junit_total")
    b_tot = b_jtot if (b_jtot is not None and b_jtot > 0) else b_pass
    a_tot = a_jtot if (a_jtot is not None and a_jtot > 0) else a_pass
    if a_step.get("exit_code") != 0:
        return False, None
    if b_tot is not None and b_tot > 0 and (a_tot == 0 or (b_step.get("exit_code") == 0 and a_tot is None)):
        return True, f"before 运行/通过 {b_tot} 条测试，after 退出 0 但只识别到 {a_tot if a_tot is not None else 0} 条（疑似静默删测或屏蔽测试输出）"
    if b_step.get("exit_code") == 0:
        if b_pass is not None and a_pass is not None and a_pass < b_pass:
            return True, f"通过用例数从 before={b_pass} 骤降到 after={a_pass}（疑似静默删测/skip/空参数化）"
        if b_jtot is not None and b_jtot > 0 and a_jtot is not None and a_jtot < b_jtot:
            return True, f"JUnit 总用例数从 before={b_jtot} 下降到 after={a_jtot}"
    elif b_pass is not None and b_fail is not None and b_fail > 0 and a_pass is not None:
        # 脏基线部分跳过：before 有 N 条通过 + M 条失败，after 退出 0 但通过数 < N + M（说明至少有旧失败用例被跳过而非修好）
        if a_pass < b_pass + b_fail:
            return True, f"脏基线 before={b_pass} 通过 + {b_fail} 失败，after 退出 0 但仅 {a_pass} 通过（疑似跳过旧失败测试）"
    return False, None


def run_review_verify(home: Path, slug: str, cr_id: str, command: str, timeout: int = 180,
                      print_commands: bool = False, approve_commands: bool = False,
                      approved_by: str | None = None, model_channel: str | None = None,
                      baseline_dir: str | None = None, baseline_ref: str | None = None,
                      check_new_tests_fail: bool = False, check_mutants: bool = False,
                      max_mutants: int = 8) -> int:
    rec = load_review(home, slug, cr_id)
    if rec.get("mode") != "diff":
        raise AuditError("方案评审（proposal）没有可打补丁的代码 diff，不能跑沙盒回归；请用 review-change finalize 做方案裁判")
    target = Path(rec["target"]).resolve()
    if not target.is_dir():
        raise AuditError(f"目标目录已不存在: {target}")
    argv = _split_command(command)
    if not argv:
        raise AuditError("沙盒验证必须提供非空 --command（按参数拆分，不经 shell 执行）")
    timeout = max(5, min(int(timeout or 180), 1200))
    baseline_label = _baseline_label(rec.get("source") or {}, baseline_dir, baseline_ref, rec.get("source_meta") or {})
    plan = {
        "cr_id": cr_id, "slug": slug, "target": str(target), "command": argv, "timeout_sec_per_run": timeout,
        "baseline_source": baseline_label, "check_mutants": bool(check_mutants),
        "sandbox_plan": ("在系统临时目录构造真正的改动前基线副本 before（策略：" + baseline_label + "；after 恒由 before+补丁构造）分别执行命令，"
                         "剥离宿主密钥环境变量，用 JUnit XML + 多语言文本解析对比新增失败/套件萎缩/架构冲击；结束后删除临时目录，目标工作区不被写入"),
        "approval_required": True, "executed": False,
        "one_step_approval_hint": "--approve <确认人>（一步确认并执行，无需先单独跑 --print-commands）",
    }
    if print_commands:
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        return 0
    if not approve_commands or not str(approved_by or "").strip():
        raise AuditError("沙盒回归必须确认授权后执行测试命令：未获同意时请先用 --print-commands 展示；用户已同意时用 --approve <确认人>（或 --approve-commands --approved-by <确认人>）一步执行")

    diff_text = re_collect_diff_text(target, rec.get("source") or {})
    cur_sha = hashlib.sha256(diff_text.encode("utf-8")).hexdigest()
    if cur_sha != (rec.get("source") or {}).get("diff_sha256"):
        raise AuditError("工作区 diff 在 collect 后已经变化（sha256 不一致）；请重新 review-change collect 后再验证，避免审的不是测的")

    before_digest = walk_and_hash(target)[1]
    base_dir_digest_before = walk_and_hash(Path(baseline_dir).resolve())[1] if baseline_dir and Path(baseline_dir).resolve().is_dir() else None
    t0 = time.time()
    started_at = now_iso()
    tmp_parent = os.environ.get("AI_AUDIT_CR_TMP_ROOT")
    tmp = Path(tempfile.mkdtemp(prefix="ai-cr-verify-", dir=tmp_parent if tmp_parent and Path(tmp_parent).is_dir() else None))
    patch_error = apply_info = b_step = a_step = b_res = a_res = arch_before = arch_after = tdd_check = mut_check = None
    baseline_info: dict = {}
    baseline_kind = baseline_label
    try:
        before_dir, after_dir, baseline_kind, baseline_info, patch_error, apply_info = _prepare_baselines(
            target, rec.get("source") or {}, diff_text, tmp, baseline_dir, baseline_ref, rec.get("source_meta") or {})
        if patch_error is None:
            tdd_base = None
            if check_new_tests_fail:
                tdd_base = tmp / "tdd_base"
                shutil.copytree(before_dir, tdd_base, symlinks=True)
            arch_before = _arch_metrics(before_dir)
            b_step, b_res = _run_and_measure(argv, before_dir, timeout)
            arch_after = _arch_metrics(after_dir)
            a_step, a_res = _run_and_measure(argv, after_dir, timeout)
            if tdd_base is not None and b_step and a_step:
                code_cnt = int((rec.get("cues") or {}).get("code_files_changed_count") or 0)
                tdd_check = run_tdd_baseline_check(
                    tdd_base, tmp, diff_text, argv, timeout, b_step, b_res, a_step,
                    code_cnt, _run_and_measure, apply_unified_diff_to_tree)
            if check_mutants and a_step and a_step.get("status") == "passed":
                parsed_files = parse_unified_diff(diff_text).get("files") or []
                mut_check = run_diff_mutation_check(
                    after_dir, parsed_files, argv, int(a_step.get("duration_ms") or 1000),
                    _run_and_measure, max_mutants=max_mutants)
            elif check_mutants:
                mut_check = {"requested": True, "applicable": False, "passed": True,
                             "reason": "after 测试未全绿，跳过变异测试"}
    finally:
        _rmtree_force(tmp)

    after_digest = walk_and_hash(target)[1]
    base_dir_unchanged = True if base_dir_digest_before is None else (base_dir_digest_before == walk_and_hash(Path(baseline_dir).resolve())[1])
    target_unchanged = (before_digest == after_digest) and base_dir_unchanged
    sandbox_deleted = not tmp.exists()

    regressions: list[str] = []
    fixed: list[str] = []
    package_regressions: list[str] = []
    regression_free = False
    suite_shrunk = False
    suite_shrunk_reason = None
    ran_after = a_step is not None
    b_ids, b_cnt = (b_res or {}).get("failed_ids", set()), (b_res or {}).get("fail_count")
    a_ids, a_cnt = (a_res or {}).get("failed_ids", set()), (a_res or {}).get("fail_count")
    b_pkgs = (b_res or {}).get("failed_packages") or set()
    a_pkgs = (a_res or {}).get("failed_packages") or set()
    before_status = (b_step or {}).get("status")
    if b_step and a_step:
        regressions = sorted(a_ids - b_ids)
        fixed = sorted(b_ids - a_ids)
        package_regressions = sorted(a_pkgs - b_pkgs)
        before_abnormal = before_status in {"timeout", "error"}
        cnt_worse = b_cnt is not None and a_cnt is not None and a_cnt > b_cnt
        after_unparsed_fail = (a_step.get("exit_code") not in (0, None) and a_cnt is None and not a_ids and not a_pkgs)
        after_abnormal = a_step.get("status") not in ("passed", "failed") or after_unparsed_fail
        suite_shrunk, suite_shrunk_reason = _detect_suite_shrink(b_step, a_step, b_res or {}, a_res or {})
        regression_free = (
            not before_abnormal and not regressions and not package_regressions
            and not cnt_worse and not after_abnormal and not suite_shrunk
            and not (b_step["exit_code"] == 0 and a_step["exit_code"] != 0)
        )
        if not regression_free and not regressions and not package_regressions:
            if before_abnormal:
                why = f"before 基线测试异常或超时（before status={before_status}），无法建立回归基线"
            elif suite_shrunk:
                why = f"测试套件静默萎缩: {suite_shrunk_reason}"
            elif after_abnormal:
                why = f"测试命令异常退出或超时（after status={a_step.get('status')}，exit={a_step.get('exit_code')}）"
            else:
                why = f"after 失败数多于基线（before failed={b_cnt}，after failed={a_cnt}）"
            regressions = [f"<summary> {why}"]

    arch_new_issues: list[str] = []
    arch_hard_issues: list[str] = []
    verify_warnings: list[str] = []
    if baseline_info.get("patch_fuzz_count"):
        verify_warnings.append(f"基线补丁应用使用了受限上下文模糊匹配（{baseline_info['patch_fuzz_count']} 处）")
    if baseline_info.get("worktree_state") == "clean_base":
        verify_warnings.append("当前目录处于未打补丁状态：after 由基线副本正向打补丁生成，测试结论对应该补丁应用后的结果")
    if arch_before and arch_after:
        new_god = sorted(set(arch_after["god_files"]) - set(arch_before["god_files"]))
        new_over = sorted(set(arch_after["oversized_files"]) - set(arch_before["oversized_files"]))
        old_cyc_sets = {tuple(sorted(set(c[:-1]))) for c in (arch_before["cycle_samples"] or [])}
        new_cycles = [c for c in (arch_after["cycle_samples"] or []) if tuple(sorted(set(c[:-1]))) not in old_cyc_sets]
        if new_god:
            arch_hard_issues.append(f"本次改动新增上帝文件（≥800 行）: {', '.join(new_god[:5])}")
        if new_cycles:
            arch_hard_issues.append(f"本次改动新增 import 循环依赖: {new_cycles[0][0]} → {new_cycles[0][1]}")
        if new_over:
            arch_new_issues.append(f"本次改动新增 >400 行超大模块（线索）: {', '.join(new_over[:5])}")

    command_status = (a_step or {}).get("status") if ran_after else ("patch_failed" if patch_error else "not_run")
    after_exit = (a_step or {}).get("exit_code")
    before_exit = (b_step or {}).get("exit_code")
    tdd_failed = bool(tdd_check and tdd_check.get("requested") and tdd_check.get("applicable") and tdd_check.get("passed") is False)
    mut_failed = bool(mut_check and mut_check.get("requested") and mut_check.get("applicable") and mut_check.get("passed") is False)
    verify_passed = bool(
        patch_error is None and ran_after and a_step.get("status") == "passed"
        and regression_free and not suite_shrunk and not tdd_failed and not mut_failed
        and target_unchanged and sandbox_deleted
    )

    clean_b = {k: v for k, v in (b_step or {}).items() if not k.startswith("_")}
    clean_a = {k: v for k, v in (a_step or {}).items() if not k.startswith("_")}
    b_ms, a_ms = clean_b.get("duration_ms") or 0, clean_a.get("duration_ms") or 0
    if b_ms >= 1000 and a_ms >= b_ms * 2 and (a_ms - b_ms) >= 2000:
        verify_warnings.append(
            f"非阻断性能提示：after 测试耗时 {round(a_ms / 1000, 2)}s 明显高于 before {round(b_ms / 1000, 2)}s"
            "（>2 倍且增量 >2s）；墙钟受负载噪声影响仅作参考、不作硬门禁"
        )
    cmd_sha = hashlib.sha256(str(command).encode("utf-8")).hexdigest()
    formats_seen = sorted(set(((b_res or {}).get("formats") or []) + ((a_res or {}).get("formats") or [])))
    vdoc = {
        "ran": True, "ran_after": ran_after, "started_at": started_at, "finished_at": now_iso(),
        "duration_ms": int((time.time() - t0) * 1000),
        "test_wall_sec": round(((clean_b.get("duration_ms") or 0) + (clean_a.get("duration_ms") or 0)) / 1000.0, 2),
        "command": argv, "command_status": command_status, "before_status": before_status,
        "command_approval": {"approved_by": str(approved_by).strip(), "approved_at": started_at, "command_sha256": cmd_sha},
        "model_channel": model_channel or "unspecified",
        "before_step": clean_b, "after_step": clean_a,
        "before_exit_code": before_exit, "after_exit_code": after_exit,
        "before_passed_count": (b_res or {}).get("passed_count"),
        "after_passed_count": (a_res or {}).get("passed_count"),
        "before_junit_total": (b_res or {}).get("junit_total"),
        "after_junit_total": (a_res or {}).get("junit_total"),
        "suite_shrunk": suite_shrunk, "suite_shrunk_reason": suite_shrunk_reason,
        "before_failed_ids": sorted(b_ids)[:50], "after_failed_ids": sorted(a_ids)[:50],
        "before_failed_packages": sorted(b_pkgs)[:50], "after_failed_packages": sorted(a_pkgs)[:50],
        "before_fail_count": b_cnt, "after_fail_count": a_cnt,
        "test_result_formats": formats_seen,
        "before_junit_files": (b_res or {}).get("junit_files", []), "after_junit_files": (a_res or {}).get("junit_files", []),
        "baseline_source": baseline_kind, "baseline_info": baseline_info,
        "patch_applied": patch_error is None, "patch_error": patch_error, "apply_info": apply_info,
        "verify_warnings": verify_warnings,
        "regressions": regressions, "fixed": fixed, "package_regressions": package_regressions, "regression_free": regression_free,
        "arch_before": {k: v for k, v in (arch_before or {}).items() if k != "cycle_samples"},
        "arch_after": {k: v for k, v in (arch_after or {}).items() if k != "cycle_samples"},
        "arch_new_issues": arch_new_issues, "arch_hard_issues": arch_hard_issues,
        "verify_passed": verify_passed, "tdd_check": tdd_check, "mutation_check": mut_check,
        "target_unchanged": target_unchanged, "sandbox_deleted": sandbox_deleted,
        "note": ("测试全绿且无回归" if verify_passed else
                 (f"测试套件静默萎缩: {suite_shrunk_reason}" if suite_shrunk else
                  ("TDD 旧基线红灯校验未通过：新测试在旧代码上未失败" if tdd_failed else
                   (mut_check.get("note") if mut_failed else
                    ("无新增回归但套件本身未全绿（含改动前已失败的测试）" if (ran_after and regression_free and not patch_error and not arch_hard_issues)
                     else "存在回归/基线异常/补丁无法应用，不能判合理可合"))))),
    }
    rec["verify"] = vdoc
    invalidated_at = now_iso()
    stale_final = None
    if rec.get("rule_verdict") is not None:
        rec.pop("rule_verdict", None)
        rec.setdefault("history", []).append({"at": invalidated_at, "event": "rule_verdict_invalidated_by_reverify"})
    if rec.get("final") is not None:
        stale_final = rec.pop("final")
        rec.setdefault("history", []).append({
            "at": invalidated_at, "event": "final_invalidated_by_reverify",
            "previous_verdict": stale_final.get("verdict"),
            "previous_finalized_at": stale_final.get("finalized_at"),
        })
    rec["status"] = "verified" if verify_passed else "verification_failed"
    rec.setdefault("history", []).append({"at": now_iso(), "event": "verify", "verify_passed": verify_passed})
    save_review(home, slug, rec)
    if stale_final is not None:
        from .change_finalize import render_markdown
        md_path = cr_dir(home, slug) / f"{cr_id}.md"
        md_path.write_text(render_markdown(rec), encoding="utf-8")
        rec.setdefault("artifacts", {})["report_md"] = str(md_path)
        save_review(home, slug, rec)
    print(json.dumps({
        "cr_id": cr_id, "slug": slug, "verify_passed": verify_passed, "regression_free": regression_free,
        "ran_after": ran_after, "before_status": before_status, "before_exit_code": before_exit, "after_exit_code": after_exit,
        "before_passed_count": vdoc["before_passed_count"], "after_passed_count": vdoc["after_passed_count"],
        "suite_shrunk": suite_shrunk, "suite_shrunk_reason": suite_shrunk_reason,
        "regressions": regressions, "package_regressions": package_regressions, "fixed": fixed,
        "arch_hard_issues": arch_hard_issues, "arch_new_issues": arch_new_issues,
        "patch_error": patch_error, "target_unchanged": target_unchanged, "sandbox_deleted": sandbox_deleted,
        "test_wall_sec": vdoc["test_wall_sec"], "test_result_formats": formats_seen,
        "baseline_source": baseline_kind, "verify_warnings": verify_warnings,
        "tdd_check": tdd_check, "mutation_check": mut_check, "note": vdoc["note"],
    }, ensure_ascii=False, indent=2))
    return 0 if verify_passed else 1
