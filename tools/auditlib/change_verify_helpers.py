#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""change_verify 辅助模块：基线导出、补丁构造、架构指标、命令拆分与临时目录清理。"""

from __future__ import annotations

import io
import os
import shlex
import shutil
import stat
import subprocess
import tarfile
from pathlib import Path

from .audit_graph import build_import_graph
from .bridge_common import find_import_cycles
from .change_patch import apply_unified_diff_to_tree
from .core import (
    AuditError, CODE_EXTS, IGNORE_DIRS, count_lines, is_test_path,
    read_text, safe_join, safe_relative_path, walk_and_hash,
)
from .verification_probe import _copy_for_probe


def _split_command(command: str) -> list[str]:
    s = str(command or "").strip()
    if not s:
        return []
    try:
        lex = shlex.shlex(s, posix=True)
        lex.whitespace_split = True
        lex.escape = ""  # 保留 Windows 路径中的反斜杠（如 C:\tools\pytest.exe）
        return list(lex)
    except ValueError as exc:
        raise AuditError(f"--command 解析失败: {exc}")


def _rmtree_force(path: Path) -> None:
    def _onerr(func, p, _):
        try:
            os.chmod(p, stat.S_IWRITE)
        except OSError:
            pass
        func(p)
    if path.exists():
        shutil.rmtree(path, onerror=_onerr)


def _arch_metrics(root: Path) -> dict:
    code_rels, sizes = [], {}
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = [
            d for d in sorted(dirnames)
            if d.lower() not in IGNORE_DIRS and not d.lower().startswith(".git") and not (Path(dirpath) / d).is_symlink()
        ]
        for name in sorted(filenames):
            p = Path(dirpath) / name
            if p.is_symlink() or p.suffix.lower() not in CODE_EXTS:
                continue
            rel = p.relative_to(root).as_posix()
            if is_test_path(rel) or p.stat().st_size > 600_000:
                continue
            code_rels.append(rel)
            sizes[rel] = count_lines(read_text(p))
    graph = build_import_graph(root, sorted(code_rels))
    cycles = find_import_cycles(graph["nodes"], graph["edges"], max_cycles=20)
    god_files = sorted([r for r, n in sizes.items() if n >= 800])
    over_files = sorted([r for r, n in sizes.items() if n > 400])
    return {
        "max_lines": max(sizes.values(), default=0), "god_files": god_files, "god_count": len(god_files),
        "oversized_files": over_files, "oversized_count": len(over_files),
        "cycle_count_sample": len(cycles), "cycle_samples": cycles[:10],
    }


def _extract_git_ref(target: Path, ref: str, dst: Path, max_files: int = 10000, max_bytes: int = 500 * 1024 * 1024) -> dict:
    """用只读 git archive 把指定 commit 的文件树导出到临时目录（不解压符号链接，校验每条路径防穿越）。"""
    if not ref or ref.startswith("-"):
        raise AuditError(f"非法 git ref: {ref!r}")
    proc = subprocess.run(["git", "-C", str(target), "archive", "--format=tar", ref], capture_output=True, timeout=60)
    if proc.returncode != 0:
        raise AuditError(f"git archive {ref} 失败: {(proc.stderr or b'').decode('utf-8', errors='replace')[:200]}")
    dst.mkdir(parents=True, exist_ok=True)
    count = total = 0
    with tarfile.open(fileobj=io.BytesIO(proc.stdout or b""), mode="r:") as tf:
        for member in tf:
            rel = member.name
            while rel.startswith("./"):
                rel = rel[2:]
            if not rel:
                continue
            safe_relative_path(rel, "git archive 成员路径")
            if member.isdir() or not member.isfile():
                continue  # 不解压符号链接/设备等特殊条目
            count += 1
            if count > max_files:
                raise AuditError("基线快照文件数超出沙盒上限")
            fh = tf.extractfile(member)
            content = fh.read() if fh is not None else b""
            total += len(content)
            if total > max_bytes:
                raise AuditError("基线快照字节数超出沙盒上限")
            out_p = safe_join(dst, rel, "基线导出目标")
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_bytes(content)
    return {"ref": ref, "files": count, "bytes": total}


def _baseline_label(source: dict, baseline_dir: str | None, baseline_ref: str | None, source_meta: dict | None = None) -> str:
    if baseline_dir:
        return "explicit_baseline_dir"
    if source.get("kind") == "git" or baseline_ref:
        resolved = (source_meta or {}).get("resolved_base")
        return f"git_archive:{baseline_ref or resolved or source.get('base') or 'HEAD'}"
    return "external_diff_auto"


def _prepare_baselines(target: Path, source: dict, diff_text: str, tmp: Path,
                       baseline_dir: str | None, baseline_ref: str | None,
                       source_meta: dict | None = None) -> tuple[Path, Path, str, dict, str | None, dict | None]:
    """构造 before 与 after（after 恒等于 before + 补丁），返回 (before, after, baseline_kind, baseline_info, patch_error, apply_info)。"""
    before_dir = tmp / "before"
    after_dir = tmp / "after"
    b_info: dict = {}
    patch_error = None
    apply_info = None

    if baseline_dir:
        bpath = Path(baseline_dir).resolve()
        if not bpath.is_dir():
            return before_dir, after_dir, "explicit_baseline_dir", {}, f"--baseline-dir 不存在或不是目录: {bpath}", None
        _copy_for_probe(bpath, before_dir)
        b_info = {"baseline_dir": str(bpath), "baseline_digest": walk_and_hash(bpath)[1]}
        kind = "explicit_baseline_dir"
    elif source.get("kind") == "git" or baseline_ref:
        resolved = (source_meta or {}).get("resolved_base")
        ref = baseline_ref or resolved or source.get("base") or "HEAD"
        try:
            b_info = _extract_git_ref(target, ref, before_dir)
            kind = f"git_archive:{ref}"
        except AuditError as exc:
            return before_dir, after_dir, f"git_archive:{ref}", {}, str(exc), None
    else:
        orig_copy = tmp / "orig"
        _copy_for_probe(target, orig_copy)
        kind = "external_diff_auto"
        detected = False
        try:
            _copy_for_probe(orig_copy, before_dir)
            r_info = apply_unified_diff_to_tree(before_dir, diff_text, reverse=True, allow_fuzz=True)
            b_info = {"worktree_state": "contains_changes", "reverse_apply": r_info}
            detected = True
        except AuditError as exc_rev:
            _rmtree_force(before_dir)
            try:
                probe_after = tmp / "probe_after"
                _copy_for_probe(orig_copy, probe_after)
                apply_unified_diff_to_tree(probe_after, diff_text, reverse=False, allow_fuzz=True)
                _rmtree_force(probe_after)
                _copy_for_probe(orig_copy, before_dir)
                b_info = {"worktree_state": "clean_base"}
                detected = True
            except AuditError as exc_fwd:
                patch_error = (
                    f"外部 diff 既无法反向还原当前目录副本（{str(exc_rev)[:160]}），也无法在干净副本上正向应用"
                    f"（{str(exc_fwd)[:160]}）。请用 --baseline-dir 指定改动前的基线目录。"
                )
        if not detected and patch_error is None:
            patch_error = "未能构造外部 diff 的基线"

    if patch_error is None:
        shutil.copytree(before_dir, after_dir)
        try:
            apply_info = apply_unified_diff_to_tree(after_dir, diff_text, reverse=False, allow_fuzz=True)
            b_info["patch_fuzz_count"] = (b_info.get("reverse_apply") or {}).get("fuzz_count", 0) + apply_info.get("fuzz_count", 0)
        except AuditError as exc:
            patch_error = f"补丁无法应用到基线副本 after: {exc}"
    return before_dir, after_dir, kind, b_info, patch_error, apply_info
