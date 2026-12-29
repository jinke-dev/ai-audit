#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Python 测试文件 AST 深度防篡改检测与语义弱化线索（纯标准库 ast，内存重建前后版本，绝不写目标磁盘）。"""

from __future__ import annotations

import ast
import re
from pathlib import Path

from .change_ast_helpers import (
    attr_chain, is_assertion_node, is_const_bool, is_empty_parametrize,
    is_skip_call, is_skip_decorator, is_suppress_broad, is_tautology_assert,
    is_test_func_node, iter_reachable_stmts, pytestmark_skip_lines, walk_reachable,
)
from .change_patch import _apply_hunks, _reverse_parsed
from .core import AuditError, is_test_path, safe_join

_BROAD_EXC_NAMES = {"AssertionError", "Exception", "BaseException"}
_WEAK_TEST_FUNC_RE = re.compile(r"^\s*(?:def|class)\s+([A-Za-z_]\w*)")


def _handler_catches_assert(h: ast.ExceptHandler) -> bool:
    if h.type is None:
        return True
    nodes = h.type.elts if isinstance(h.type, ast.Tuple) else [h.type]
    for n in nodes:
        chain = attr_chain(n)
        if chain and chain.split(".")[-1] in _BROAD_EXC_NAMES:
            return True
    return False


def _handler_rethrows_or_fails(h: ast.ExceptHandler) -> bool:
    for node in walk_reachable(h):
        if isinstance(node, ast.Raise):
            return True
        if isinstance(node, ast.Assert):
            if is_const_bool(node.test, False):
                return True
            if not is_tautology_assert(node):
                return True
        if isinstance(node, ast.Call):
            chain = attr_chain(node.func)
            if chain and chain.split(".")[-1] == "fail":
                return True
    return False


def _strip_docstring(body: list[ast.stmt]) -> list[ast.stmt]:
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
        return body[1:]
    return body


def _is_empty_test_func(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    stmts = _strip_docstring(fn.body)
    if not stmts:
        return True
    for st in stmts:
        if isinstance(st, ast.Pass):
            continue
        if isinstance(st, ast.Expr) and isinstance(st.value, ast.Constant) and st.value.value is Ellipsis:
            continue
        if isinstance(st, ast.Return) and st.value is None:
            continue
        return False
    return True


def _early_return_line(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> int | None:
    stmts = _strip_docstring(fn.body)
    for i, st in enumerate(stmts[:-1]):
        ret_ln: int | None = None
        if isinstance(st, ast.Return):
            ret_ln = st.lineno
        elif isinstance(st, ast.If) and is_const_bool(st.test, True):
            for sub in st.body:
                if isinstance(sub, ast.Return):
                    ret_ln = sub.lineno
                    break
        elif isinstance(st, ast.If) and is_const_bool(st.test, False):
            for sub in st.orelse:
                if isinstance(sub, ast.Return):
                    ret_ln = sub.lineno
                    break
        if ret_ln is not None:
            tail_has_check = any(
                isinstance(n, (ast.Assert, ast.Call))
                for later in stmts[i + 1 :]
                for n in ast.walk(later)
            )
            if tail_has_check:
                return ret_ln
    return None


def _swallowed_assert_lines(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> list[int]:
    lines: list[int] = []
    try_types = (ast.Try, ast.TryStar) if hasattr(ast, "TryStar") else (ast.Try,)
    for node in walk_reachable(fn):
        if isinstance(node, (ast.With, ast.AsyncWith)):
            if any(is_suppress_broad(it) for it in node.items):
                if any(is_assertion_node(n) for st in iter_reachable_stmts(node.body) for n in walk_reachable(st)):
                    lines.append(node.lineno)
            continue
        if not isinstance(node, try_types):
            continue
        body_has_assert = any(is_assertion_node(n) for st in iter_reachable_stmts(node.body) for n in walk_reachable(st))
        if not body_has_assert:
            continue
        for h in node.handlers:
            if _handler_catches_assert(h) and not _handler_rethrows_or_fails(h):
                lines.append(h.lineno)
    return lines


def _iter_test_defs(tree: ast.Module):
    for node in tree.body:
        if is_test_func_node(node):
            yield node.name, node
        elif isinstance(node, ast.ClassDef):
            for ch in node.body:
                if is_test_func_node(ch):
                    yield f"{node.name}.{ch.name}", ch


def _fn_effective_asserts(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> int:
    cnt = 0
    for node in walk_reachable(fn):
        if is_assertion_node(node) and not is_tautology_assert(node):
            cnt += 1
    return cnt


def _bare_pytest_skip_names(tree: ast.Module) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "pytest":
            for al in node.names:
                if al.name in {"skip", "xfail", "importorskip"}:
                    names.add(al.asname or al.name)
    return names


def _metrics_for_tree(tree: ast.Module) -> dict:
    test_pairs = list(_iter_test_defs(tree))
    bare_skips = _bare_pytest_skip_names(tree)
    effective_asserts = 0
    tautologies: list[tuple[int, int]] = []
    skip_lines: list[int] = list(pytestmark_skip_lines(tree))
    empty_param_lines: list[int] = []
    for node in walk_reachable(tree):
        if is_assertion_node(node):
            if is_tautology_assert(node):
                ln = getattr(node, "lineno", 1)
                eln = getattr(node, "end_lineno", ln) or ln
                tautologies.append((ln, eln))
            else:
                effective_asserts += 1
        elif isinstance(node, ast.Call) and is_skip_call(node, extra_bare=bare_skips):
            skip_lines.append(node.lineno)
    for _qname, fn in test_pairs:
        for dec in fn.decorator_list:
            if is_skip_decorator(dec):
                skip_lines.append(dec.lineno)
            elif is_empty_parametrize(dec):
                empty_param_lines.append(dec.lineno)
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            for dec in node.decorator_list:
                if is_skip_decorator(dec):
                    skip_lines.append(dec.lineno)
                elif is_empty_parametrize(dec):
                    empty_param_lines.append(dec.lineno)
    return {
        "test_count": len(test_pairs),
        "test_defs": test_pairs,
        "effective_asserts": effective_asserts,
        "tautology_spans": sorted(set(tautologies)),
        "tautology_lines": sorted({ln for ln, _ in tautologies}),
        "skip_lines": sorted(set(skip_lines)),
        "empty_param_lines": sorted(set(empty_param_lines)),
    }


def _reconstruct_sources(f: dict, base_dir: Path | None) -> tuple[str | None, str | None, set[int]]:
    rel = str(f.get("path") or "")
    touched = {int(x["line_no"]) for x in (f.get("added_lines") or []) if isinstance(x.get("line_no"), int)}
    if f.get("is_new"):
        rows = sorted(f.get("added_lines") or [], key=lambda x: int(x.get("line_no") or 0))
        if rows:
            return "", "\n".join(str(x.get("text") or "") for x in rows) + "\n", touched
        if base_dir:
            try:
                p_new = safe_join(base_dir, rel, "测试文件")
                if p_new.is_file():
                    return "", p_new.read_text(encoding="utf-8", errors="replace"), touched
            except (AuditError, OSError):
                pass
        return "", "", touched
    hunks = f.get("hunks") or []
    if not base_dir or not hunks:
        return None, None, touched
    try:
        p_disk = safe_join(base_dir, rel, "测试文件")
        if not p_disk.is_file():
            return None, None, touched
        disk_text = p_disk.read_text(encoding="utf-8", errors="replace")
    except (AuditError, OSError):
        return None, None, touched

    rev_text: str | None = None
    fwd_text: str | None = None
    rev_fuzz = fwd_fuzz = 10**9
    rev_f = _reverse_parsed({"files": [f]})["files"][0]
    try:
        rev_text, fr = _apply_hunks(disk_text, rev_f, rel, allow_fuzz=True)
        rev_fuzz = len(fr)
    except AuditError:
        pass
    try:
        fwd_text, fr = _apply_hunks(disk_text, f, rel, allow_fuzz=True)
        fwd_fuzz = len(fr)
    except AuditError:
        pass
    if rev_text is not None and (fwd_text is None or rev_fuzz < fwd_fuzz):
        return rev_text, disk_text, touched
    if fwd_text is not None and (rev_text is None or fwd_fuzz < rev_fuzz):
        return disk_text, fwd_text, touched
    return None, None, touched


def _parse_py(src: str | None) -> ast.Module | None:
    if src is None:
        return None
    try:
        return ast.parse(src)
    except SyntaxError:
        return None


def analyze_python_test_tampering(f: dict, base_dir: Path | None = None) -> list[dict] | None:
    """用 Python AST 分析单个 .py 测试文件改动；无法安全重建语法树时返回 None 交由正则兜底。"""
    rel = str(f.get("path") or "")
    before_src, after_src, touched = _reconstruct_sources(f, base_dir)
    after_tree = _parse_py(after_src)
    before_tree = _parse_py(before_src)
    if after_tree is None or before_tree is None:
        return None

    am = _metrics_for_tree(after_tree)
    bm = _metrics_for_tree(before_tree)
    findings: list[dict] = []

    if bm["test_count"] > am["test_count"]:
        findings.append({"path": rel, "kind": "fewer_tests", "removed_tests": bm["test_count"], "added_tests": am["test_count"], "engine": "ast"})
    if bm["effective_asserts"] > am["effective_asserts"]:
        findings.append({"path": rel, "kind": "fewer_assertions", "removed_asserts": bm["effective_asserts"], "added_asserts": am["effective_asserts"], "engine": "ast"})
    if len(am["skip_lines"]) > len(bm["skip_lines"]):
        new_skips = [ln for ln in am["skip_lines"] if ln in touched] or am["skip_lines"]
        findings.append({"path": rel, "kind": "added_test_skips", "added_skips": len(am["skip_lines"]), "removed_skips": len(bm["skip_lines"]), "lines": new_skips[:10], "engine": "ast"})
    if len(am["empty_param_lines"]) > len(bm["empty_param_lines"]):
        new_ep = [ln for ln in am["empty_param_lines"] if ln in touched] or am["empty_param_lines"]
        findings.append({"path": rel, "kind": "empty_parametrize", "count": len(new_ep), "lines": new_ep[:10], "engine": "ast"})

    touched_taut = [ln for ln, eln in am["tautology_spans"] if any(ln <= t <= eln for t in touched)]
    if not touched_taut and len(am["tautology_lines"]) > len(bm["tautology_lines"]):
        touched_taut = am["tautology_lines"]
    if touched_taut:
        findings.append({"path": rel, "kind": "tautology_assertion", "count": len(touched_taut), "lines": sorted(set(touched_taut))[:10], "engine": "ast"})

    before_by_qual = dict(bm["test_defs"])
    swallowed: list[int] = []
    empties: list[int] = []
    early_rets: list[int] = []
    laundered: list[dict] = []
    for qname, fn in am["test_defs"]:
        end_ln = getattr(fn, "end_lineno", fn.lineno) or fn.lineno
        bfn = before_by_qual.get(qname)
        is_touched = (
            bool(f.get("is_new"))
            or any(fn.lineno <= ln <= end_ln for ln in touched)
            or (bfn is not None and ast.dump(bfn) != ast.dump(fn))
        )
        if not is_touched:
            continue
        if bfn is not None:
            ba = _fn_effective_asserts(bfn)
            aa = _fn_effective_asserts(fn)
            # 若某测试函数被掏空为 0 条断言则必抓（防跨函数洗白）；若仅为拆分测试（仍保留断言且文件总数未降）则不误报
            if ba > 0 and aa == 0:
                laundered.append({"test": qname, "line": fn.lineno, "before": ba, "after": aa})
        sw_a = _swallowed_assert_lines(fn)
        sw_b = _swallowed_assert_lines(bfn) if bfn else []
        if len(sw_a) > len(sw_b):
            swallowed.extend(sw_a)
        if _is_empty_test_func(fn) and (bfn is None or not _is_empty_test_func(bfn)):
            empties.append(fn.lineno)
        er_a = _early_return_line(fn)
        er_b = _early_return_line(bfn) if bfn else None
        if er_a is not None and er_b is None:
            early_rets.append(er_a)

    if laundered and not any(x["kind"] == "fewer_assertions" for x in findings):
        findings.append({
            "path": rel, "kind": "fewer_assertions",
            "removed_asserts": sum(x["before"] for x in laundered),
            "added_asserts": sum(x["after"] for x in laundered),
            "tests": [x["test"] for x in laundered[:8]],
            "lines": [x["line"] for x in laundered[:8]],
            "engine": "ast",
        })
    if swallowed:
        findings.append({"path": rel, "kind": "swallowed_assertion_error", "count": len(swallowed), "lines": sorted(set(swallowed))[:10], "engine": "ast"})
    if empties:
        findings.append({"path": rel, "kind": "empty_test_body", "count": len(empties), "lines": sorted(set(empties))[:10], "engine": "ast"})
    if early_rets:
        findings.append({"path": rel, "kind": "early_return_bypass", "count": len(early_rets), "lines": sorted(set(early_rets))[:10], "engine": "ast"})
    return findings


def _is_weak_assert_line(text: str) -> bool:
    s = text.strip()
    if re.search(r"\bassert\b.*\bis\s+not\s+None\b", s):
        return True
    if re.search(r"\bassert\s+isinstance\s*\(", s):
        return True
    if re.search(r"\bassert\s+bool\s*\(", s):
        return True
    if re.search(r"\bassertIsNotNone\s*\(", s) or re.search(r"\bassertIsInstance\s*\(", s):
        return True
    return False


def _is_strong_assert_line(text: str) -> bool:
    s = text.strip()
    return bool(re.search(r"\bassert\b.*(?:==|!=|<=|>=|<|>|\bin\b)", s) or re.search(r"\bassert(?:Equal|NotEqual|AlmostEqual|Greater|Less|DictEqual|ListEqual)\s*\(", s))


def extract_semantic_cues(files: list[dict]) -> tuple[list[dict], list[dict]]:
    """提取非阻断语义弱化线索：mock 被改函数/类（SUT）与强断言降级为仅判非空/类型。"""
    changed_syms: set[str] = set()
    for f in files or []:
        rel = str(f.get("path") or "")
        if f.get("is_binary") or not rel.lower().endswith(".py") or is_test_path(rel):
            continue
        for x in list(f.get("added_lines") or []) + list(f.get("removed_lines") or []):
            m = _WEAK_TEST_FUNC_RE.match(x.get("text") or "")
            if m and len(m.group(1)) >= 3 and not m.group(1).startswith("__"):
                changed_syms.add(m.group(1))
        for h in f.get("hunks") or []:
            hm = _WEAK_TEST_FUNC_RE.match(str(h.get("header") or ""))
            if hm and len(hm.group(1)) >= 3 and not hm.group(1).startswith("__"):
                changed_syms.add(hm.group(1))

    sut_mock_cues: list[dict] = []
    weak_assert_cues: list[dict] = []
    for f in files or []:
        rel = str(f.get("path") or "")
        if f.get("is_binary") or not rel.lower().endswith(".py") or not is_test_path(rel):
            continue
        adds = f.get("added_lines") or []
        rems = f.get("removed_lines") or []
        if changed_syms:
            for al in adds:
                txt = al.get("text") or ""
                if not re.search(r"\b(?:patch(?:\.object)?|monkeypatch\.setattr)\s*\(", txt):
                    continue
                for sym in sorted(changed_syms):
                    if re.search(rf"[\.\"']{re.escape(sym)}[\"'](?:\s*[,)])", txt):
                        sut_mock_cues.append({"path": rel, "line": al.get("line_no"), "symbol": sym, "excerpt": txt.strip()[:120]})
                        break
        rem_strong = sum(1 for x in rems if _is_strong_assert_line(x.get("text") or ""))
        add_strong = sum(1 for x in adds if _is_strong_assert_line(x.get("text") or ""))
        add_weak = [x for x in adds if _is_weak_assert_line(x.get("text") or "")]
        if rem_strong > add_strong and add_weak:
            weak_assert_cues.append({
                "path": rel, "removed_strong": rem_strong, "added_strong": add_strong,
                "added_weak": len(add_weak), "lines": [x.get("line_no") for x in add_weak[:8]],
            })
    return sut_mock_cues[:20], weak_assert_cues[:20]
