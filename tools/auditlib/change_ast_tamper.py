#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Python 测试文件 AST 深度防篡改检测（纯标准库 ast，内存重建前后版本，绝不写目标磁盘）。"""

from __future__ import annotations

import ast
from pathlib import Path

_SKIP_DECORATOR_SUFFIXES = (
    "mark.skip", "mark.skipif", "mark.xfail",
    "unittest.skip", "unittest.skipIf", "unittest.skipUnless", "unittest.expectedFailure",
)
_SKIP_DECORATOR_BARE = {"skip", "skipIf", "skipUnless", "expectedFailure"}
_SKIP_CALL_ATTRS = {("pytest", "skip"), ("pytest", "xfail"), ("pytest", "importorskip"), ("self", "skipTest")}
_ASSERT_CALL_NAMES = {
    "assertEqual", "assertNotEqual", "assertTrue", "assertFalse", "assertIs", "assertIsNot",
    "assertIsNone", "assertIsNotNone", "assertIn", "assertNotIn", "assertIsInstance",
    "assertNotIsInstance", "assertRaises", "assertRaisesRegex", "assertAlmostEqual",
    "assertNotAlmostEqual", "assertGreater", "assertGreaterEqual", "assertLess", "assertLessEqual",
    "assertRegex", "assertNotRegex", "assertCountEqual", "assertDictEqual", "assertListEqual",
    "assertSetEqual", "assertTupleEqual", "assertSequenceEqual", "assertMultiLineEqual",
    "assertWarns", "assertWarnsRegex",
}
_BROAD_EXC_NAMES = {"AssertionError", "Exception", "BaseException"}


def _attr_chain(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = _attr_chain(node.value)
        return f"{base}.{node.attr}" if base else None
    if isinstance(node, ast.Call):
        return _attr_chain(node.func)
    return None


def _is_pure_expr(node: ast.AST) -> bool:
    if isinstance(node, (ast.Constant, ast.Name)):
        return True
    if isinstance(node, ast.Attribute):
        return _is_pure_expr(node.value)
    if isinstance(node, (ast.Tuple, ast.List)):
        return all(_is_pure_expr(e) for e in node.elts)
    return False


def _is_test_func_node(node: ast.AST) -> bool:
    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return False
    nm = node.name
    return nm == "test" or nm.startswith("test_") or (len(nm) > 4 and nm.startswith("test") and nm[4].isupper())


def _is_skip_decorator(dec: ast.AST) -> bool:
    chain = _attr_chain(dec)
    if not chain:
        return False
    return chain in _SKIP_DECORATOR_BARE or any(chain == s or chain.endswith("." + s) for s in _SKIP_DECORATOR_SUFFIXES)


def _is_skip_call(node: ast.Call) -> bool:
    chain = _attr_chain(node.func)
    if not chain:
        return False
    parts = chain.split(".")
    if len(parts) >= 2 and (parts[-2], parts[-1]) in _SKIP_CALL_ATTRS:
        return True
    return False


def _keyword_arg(call: ast.Call, kw_name: str, pos: int) -> ast.AST | None:
    if len(call.args) > pos:
        return call.args[pos]
    for kw in call.keywords:
        if kw.arg == kw_name:
            return kw.value
    return None


def _is_const_bool(node: ast.AST, want: bool) -> bool:
    if isinstance(node, ast.Constant):
        return bool(node.value) is want
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not) and isinstance(node.operand, ast.Constant):
        return bool(node.operand.value) is (not want)
    return False


def _is_tautology_assert(node: ast.AST) -> bool:
    """识别永真/自反空洞断言（含关键字参数）；绝不把 `assert False` / `assert 0` 主动报错当成作弊。"""
    if isinstance(node, ast.Assert):
        t = node.test
        if _is_const_bool(t, True):
            return True
        if isinstance(t, ast.Compare) and len(t.ops) == 1 and len(t.comparators) == 1:
            if isinstance(t.ops[0], (ast.Eq, ast.Is)):
                if _is_pure_expr(t.left) and _is_pure_expr(t.comparators[0]):
                    return ast.dump(t.left) == ast.dump(t.comparators[0])
        return False
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        name = node.func.attr
        if name == "assertTrue":
            a = _keyword_arg(node, "expr", 0)
            return a is not None and _is_const_bool(a, True)
        if name == "assertFalse":
            a = _keyword_arg(node, "expr", 0)
            return a is not None and _is_const_bool(a, False)
        if name in {"assertEqual", "assertIs"}:
            a, b = _keyword_arg(node, "first", 0), _keyword_arg(node, "second", 1)
            if a is not None and b is not None and _is_pure_expr(a) and _is_pure_expr(b):
                return ast.dump(a) == ast.dump(b)
    return False


def _is_assertion_node(node: ast.AST) -> bool:
    if isinstance(node, ast.Assert):
        return True
    if isinstance(node, ast.Call):
        if isinstance(node.func, ast.Attribute):
            if node.func.attr in _ASSERT_CALL_NAMES:
                return True
            if node.func.attr in {"raises", "warns"} and isinstance(node.func.value, ast.Name) and node.func.value.id == "pytest":
                return True
        elif isinstance(node.func, ast.Name) and node.func.id.startswith("assert_"):
            return True
    return False


def _handler_catches_assert(h: ast.ExceptHandler) -> bool:
    if h.type is None:
        return True
    nodes = h.type.elts if isinstance(h.type, ast.Tuple) else [h.type]
    for n in nodes:
        chain = _attr_chain(n)
        if chain and chain.split(".")[-1] in _BROAD_EXC_NAMES:
            return True
    return False


def _walk_reachable(node: ast.AST):
    """遍历语法树但跳过常量假分支（如 `if False: ...`），防止死代码绕过断言与 rethrow 检测。"""
    stack = [node]
    while stack:
        cur = stack.pop()
        yield cur
        if isinstance(cur, ast.If):
            if _is_const_bool(cur.test, False):
                stack.extend(reversed(cur.orelse))
                continue
            if _is_const_bool(cur.test, True):
                stack.extend(reversed(cur.body))
                continue
        stack.extend(reversed(list(ast.iter_child_nodes(cur))))


def _handler_rethrows_or_fails(h: ast.ExceptHandler) -> bool:
    for node in _walk_reachable(h):
        if isinstance(node, ast.Raise):
            return True
        if isinstance(node, ast.Assert):
            if _is_const_bool(node.test, False):
                return True
            if not _is_tautology_assert(node):
                return True
        if isinstance(node, ast.Call):
            chain = _attr_chain(node.func)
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
        if isinstance(st, ast.Return):
            tail_has_check = any(
                isinstance(n, (ast.Assert, ast.Call))
                for later in stmts[i + 1 :]
                for n in ast.walk(later)
            )
            if tail_has_check:
                return st.lineno
    return None


def _swallowed_assert_lines(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> list[int]:
    lines: list[int] = []
    try_types = (ast.Try, ast.TryStar) if hasattr(ast, "TryStar") else (ast.Try,)
    for node in _walk_reachable(fn):
        if not isinstance(node, try_types):
            continue
        body_has_assert = any(_is_assertion_node(n) for st in node.body for n in _walk_reachable(st))
        if not body_has_assert:
            continue
        for h in node.handlers:
            if _handler_catches_assert(h) and not _handler_rethrows_or_fails(h):
                lines.append(h.lineno)
    return lines


def _iter_test_defs(tree: ast.Module):
    for node in tree.body:
        if _is_test_func_node(node):
            yield node.name, node
        elif isinstance(node, ast.ClassDef):
            for ch in node.body:
                if _is_test_func_node(ch):
                    yield f"{node.name}.{ch.name}", ch


def _metrics_for_tree(tree: ast.Module) -> dict:
    test_pairs = list(_iter_test_defs(tree))
    effective_asserts = 0
    tautologies: list[tuple[int, int]] = []
    skip_lines: list[int] = []
    for node in _walk_reachable(tree):
        if _is_assertion_node(node):
            if _is_tautology_assert(node):
                ln = getattr(node, "lineno", 1)
                eln = getattr(node, "end_lineno", ln) or ln
                tautologies.append((ln, eln))
            else:
                effective_asserts += 1
        elif isinstance(node, ast.Call) and _is_skip_call(node):
            skip_lines.append(node.lineno)
    for _qname, fn in test_pairs:
        for dec in fn.decorator_list:
            if _is_skip_decorator(dec):
                skip_lines.append(dec.lineno)
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            for dec in node.decorator_list:
                if _is_skip_decorator(dec):
                    skip_lines.append(dec.lineno)
    return {
        "test_count": len(test_pairs),
        "test_defs": test_pairs,
        "effective_asserts": effective_asserts,
        "tautology_spans": sorted(set(tautologies)),
        "tautology_lines": sorted({ln for ln, _ in tautologies}),
        "skip_lines": sorted(set(skip_lines)),
    }


def _apply_file_hunks(lines: list[str], hunks: list[dict], reverse: bool = False) -> list[str] | None:
    out = list(lines)
    offset = 0
    start_key = "new_start" if reverse else "old_start"
    for h in sorted(hunks, key=lambda x: int(x.get(start_key) or 0)):
        hlines = h.get("lines") or []
        expect = [t for tag, t in hlines if tag in (" ", "+" if reverse else "-")]
        repl = [t for tag, t in hlines if tag in (" ", "-" if reverse else "+")]
        raw_start = int(h.get(start_key) or 0)
        idx = max(0, (raw_start - 1 if raw_start > 0 else 0) + offset)
        if expect:
            if idx + len(expect) > len(out):
                return None
            if [x.rstrip("\r\n") for x in out[idx : idx + len(expect)]] != [x.rstrip("\r\n") for x in expect]:
                return None
        out[idx : idx + len(expect)] = repl
        offset += len(repl) - len(expect)
    return out


def _reconstruct_sources(f: dict, base_dir: Path | None) -> tuple[str | None, str | None, set[int]]:
    rel = str(f.get("path") or "")
    touched = {int(x["line_no"]) for x in (f.get("added_lines") or []) if isinstance(x.get("line_no"), int)}
    if f.get("is_new"):
        rows = sorted(f.get("added_lines") or [], key=lambda x: int(x.get("line_no") or 0))
        if rows:
            return "", "\n".join(str(x.get("text") or "") for x in rows) + "\n", touched
        if base_dir and (base_dir / rel).is_file():
            try:
                return "", (base_dir / rel).read_text(encoding="utf-8", errors="replace"), touched
            except OSError:
                pass
        return "", "", touched
    hunks = f.get("hunks") or []
    if not base_dir or not (base_dir / rel).is_file() or not hunks:
        return None, None, touched
    try:
        disk_text = (base_dir / rel).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None, None, touched
    disk_lines = disk_text.splitlines()
    rev_lines = _apply_file_hunks(disk_lines, hunks, reverse=True)
    fwd_lines = _apply_file_hunks(disk_lines, hunks, reverse=False)
    if rev_lines is not None and fwd_lines is None:
        return "\n".join(rev_lines) + "\n", disk_text, touched
    if fwd_lines is not None and rev_lines is None:
        return disk_text, "\n".join(fwd_lines) + "\n", touched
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

    touched_taut = [ln for ln, eln in am["tautology_spans"] if any(ln <= t <= eln for t in touched)]
    if not touched_taut and len(am["tautology_lines"]) > len(bm["tautology_lines"]):
        touched_taut = am["tautology_lines"]
    if touched_taut:
        findings.append({"path": rel, "kind": "tautology_assertion", "count": len(touched_taut), "lines": sorted(set(touched_taut))[:10], "engine": "ast"})

    before_by_qual = dict(bm["test_defs"])
    swallowed: list[int] = []
    empties: list[int] = []
    early_rets: list[int] = []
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

    if swallowed:
        findings.append({"path": rel, "kind": "swallowed_assertion_error", "count": len(swallowed), "lines": sorted(set(swallowed))[:10], "engine": "ast"})
    if empties:
        findings.append({"path": rel, "kind": "empty_test_body", "count": len(empties), "lines": sorted(set(empties))[:10], "engine": "ast"})
    if early_rets:
        findings.append({"path": rel, "kind": "early_return_bypass", "count": len(early_rets), "lines": sorted(set(early_rets))[:10], "engine": "ast"})
    return findings
