#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TDD 旧基线红灯校验（由 change_tamper.py 拆出以保持模块精简）。"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from .change_diff import parse_unified_diff
from .core import AuditError, is_test_path

_HUNK_HDR_RE = re.compile(r"^@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@")


def extract_test_only_diff(diff_text: str) -> tuple[str, list[str]]:
    """从 unified diff 中仅抽取非删除的测试文件分节，用于 TDD 旧基线红灯校验（跟踪 hunk 行数避免误切 `--- ` 删除行）。"""
    lines = (diff_text or "").splitlines(keepends=True)
    if not lines:
        return "", []
    has_git_hdr = any(l.startswith("diff --git ") for l in lines)
    sections: list[str] = []
    cur: list[str] = []
    old_rem = new_rem = 0
    for ln in lines:
        if has_git_hdr:
            if ln.startswith("diff --git "):
                if cur:
                    sections.append("".join(cur))
                cur = [ln]
                continue
        else:
            if old_rem > 0 or new_rem > 0:
                if ln.startswith("-"):
                    old_rem = max(0, old_rem - 1)
                elif ln.startswith("+"):
                    new_rem = max(0, new_rem - 1)
                elif ln.startswith(" "):
                    old_rem = max(0, old_rem - 1)
                    new_rem = max(0, new_rem - 1)
                cur.append(ln)
                continue
            hm = _HUNK_HDR_RE.match(ln)
            if hm:
                old_rem = int(hm.group(1) if hm.group(1) is not None else 1)
                new_rem = int(hm.group(2) if hm.group(2) is not None else 1)
            elif ln.startswith("--- ") and ln.rstrip("\r\n") != "---" and cur:
                sections.append("".join(cur))
                cur = [ln]
                continue
        if cur or not has_git_hdr:
            cur.append(ln)
    if cur:
        sections.append("".join(cur))

    kept: list[str] = []
    test_paths: list[str] = []
    for sec in sections:
        try:
            parsed = parse_unified_diff(sec)
        except AuditError:
            continue
        files = parsed.get("files") or []
        if len(files) != 1:
            continue
        f = files[0]
        rel = str(f.get("path") or "")
        if f.get("is_binary") or f.get("is_deleted") or not rel or not is_test_path(rel):
            continue
        kept.append(sec if sec.endswith("\n") else sec + "\n")
        test_paths.append(rel)
    return "".join(kept), test_paths


def run_tdd_baseline_check(before_dir: Path, tmp: Path, diff_text: str, argv: list[str], timeout: int,
                           b_step: dict, b_res: dict, a_step: dict, code_files_changed_count: int,
                           run_and_measure_fn, apply_diff_fn) -> dict:
    """将补丁中的测试改动单独打到未改旧代码基线上跑一遍，验证新测试确实会在旧代码上失败。"""
    tdd_diff, test_paths = extract_test_only_diff(diff_text)
    if code_files_changed_count == 0 or not test_paths:
        return {"requested": True, "applicable": False, "passed": True, "reason": "补丁未同时修改源码与测试文件，跳过旧基线红灯校验"}
    tdd_dir = tmp / "before_with_new_tests"
    shutil.copytree(before_dir, tdd_dir)
    try:
        apply_diff_fn(tdd_dir, tdd_diff, reverse=False, allow_fuzz=True)
    except AuditError as exc:
        return {"requested": True, "applicable": True, "test_files": test_paths, "passed": False, "error": f"测试补丁无法应用到旧基线: {exc}"}
    tdd_step, tdd_res = run_and_measure_fn(argv, tdd_dir, timeout)
    if tdd_step.get("status") in {"timeout", "error"}:
        return {"requested": True, "applicable": True, "test_files": test_paths, "passed": False, "error": f"TDD 旧基线测试执行异常: status={tdd_step.get('status')}"}
    b_ids, t_ids = b_res.get("failed_ids") or set(), tdd_res.get("failed_ids") or set()
    b_pkgs, t_pkgs = b_res.get("failed_packages") or set(), tdd_res.get("failed_packages") or set()
    b_cnt, t_cnt = b_res.get("fail_count"), tdd_res.get("fail_count")
    b_exit, t_exit = b_step.get("exit_code"), tdd_step.get("exit_code")
    full_txt = str(tdd_step.get("_full_text") or "")
    collection_err = bool(
        re.search(r"\b(?:ImportError|ModuleNotFoundError|AttributeError|NameError):", full_txt)
        and "AssertionError" not in full_txt
        and "assert " not in full_txt.lower()
    )
    new_ids = sorted(t_ids - b_ids)
    new_pkgs = sorted(t_pkgs - b_pkgs)
    cnt_worse = b_cnt is not None and t_cnt is not None and t_cnt > b_cnt
    failed_on_before = bool(new_ids or new_pkgs or (b_exit == 0 and t_exit not in (0, None)) or cnt_worse)
    return {
        "requested": True, "applicable": True, "test_files": test_paths,
        "tdd_exit_code": t_exit, "tdd_new_failed_ids": new_ids[:20],
        "tdd_new_failed_packages": new_pkgs[:20], "failed_on_before": failed_on_before,
        "inconclusive_new_symbol": bool(failed_on_before and collection_err),
        "note": ("新测试在旧代码上因 ImportError/ModuleNotFoundError/AttributeError 失败（仅证明新符号尚不存在，未证明断言覆盖真实行为）"
                 if (failed_on_before and collection_err) else None),
        "passed": failed_on_before, "duration_ms": tdd_step.get("duration_ms"),
    }
