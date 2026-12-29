#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Python AST 防篡改纯语法辅助：常量折叠、永真断言、skip/pytestmark/空 parametrize 与可达语句遍历。"""

from __future__ import annotations

import ast

SKIP_DECORATOR_SUFFIXES = (
    "mark.skip", "mark.skipif", "mark.xfail",
    "unittest.skip", "unittest.skipIf", "unittest.skipUnless", "unittest.expectedFailure",
)
SKIP_DECORATOR_BARE = {"skip", "skipIf", "skipUnless", "expectedFailure"}
SKIP_CALL_ATTRS = {
    ("pytest", "skip"), ("pytest", "xfail"), ("pytest", "importorskip"),
    ("mark", "skip"), ("mark", "skipif"), ("mark", "xfail"),
    ("self", "skipTest"),
}
ASSERT_CALL_NAMES = {
    "assertEqual", "assertNotEqual", "assertTrue", "assertFalse", "assertIs", "assertIsNot",
    "assertIsNone", "assertIsNotNone", "assertIn", "assertNotIn", "assertIsInstance",
    "assertNotIsInstance", "assertRaises", "assertRaisesRegex", "assertAlmostEqual",
    "assertNotAlmostEqual", "assertGreater", "assertGreaterEqual", "assertLess", "assertLessEqual",
    "assertRegex", "assertNotRegex", "assertCountEqual", "assertDictEqual", "assertListEqual",
    "assertSetEqual", "assertTupleEqual", "assertSequenceEqual", "assertMultiLineEqual",
    "assertWarns", "assertWarnsRegex",
}
BROAD_EXC_NAMES = {"AssertionError", "Exception", "BaseException"}
_UNSET = object()


def attr_chain(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = attr_chain(node.value)
        return f"{base}.{node.attr}" if base else None
    if isinstance(node, ast.Call):
        return attr_chain(node.func)
    return None


def eval_pure_const(node: ast.AST):
    """安全折叠无副作用的纯字面量表达式（BinOp/UnaryOp/Compare/BoolOp），非常量返回 _UNSET。"""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.UnaryOp):
        v = eval_pure_const(node.operand)
        if v is _UNSET:
            return _UNSET
        if isinstance(node.op, ast.Not):
            return not bool(v)
        if isinstance(node.op, ast.USub) and isinstance(v, (int, float)) and not isinstance(v, bool):
            return -v
        if isinstance(node.op, ast.UAdd) and isinstance(v, (int, float)) and not isinstance(v, bool):
            return +v
        return _UNSET
    if isinstance(node, ast.BinOp):
        lv, rv = eval_pure_const(node.left), eval_pure_const(node.right)
        if lv is _UNSET or rv is _UNSET:
            return _UNSET
        try:
            if isinstance(node.op, ast.Add) and type(lv) in (int, float, str) and type(rv) in (int, float, str):
                return lv + rv
            if isinstance(node.op, ast.Sub) and isinstance(lv, (int, float)) and isinstance(rv, (int, float)):
                return lv - rv
            if isinstance(node.op, ast.Mult) and isinstance(lv, (int, float)) and isinstance(rv, (int, float)):
                return lv * rv
            if isinstance(node.op, ast.Div) and isinstance(lv, (int, float)) and isinstance(rv, (int, float)) and rv != 0:
                return lv / rv
            if isinstance(node.op, ast.FloorDiv) and isinstance(lv, (int, float)) and isinstance(rv, (int, float)) and rv != 0:
                return lv // rv
            if isinstance(node.op, ast.Mod) and isinstance(lv, (int, float)) and isinstance(rv, (int, float)) and rv != 0:
                return lv % rv
        except Exception:
            return _UNSET
        return _UNSET
    if isinstance(node, ast.BoolOp):
        vals = [eval_pure_const(v) for v in node.values]
        if any(v is _UNSET for v in vals):
            return _UNSET
        return all(bool(v) for v in vals) if isinstance(node.op, ast.And) else any(bool(v) for v in vals)
    if isinstance(node, ast.Compare) and len(node.ops) == 1 and len(node.comparators) == 1:
        lv, rv = eval_pure_const(node.left), eval_pure_const(node.comparators[0])
        if lv is _UNSET or rv is _UNSET:
            return _UNSET
        op = node.ops[0]
        try:
            if isinstance(op, ast.Eq):
                return lv == rv
            if isinstance(op, ast.NotEq):
                return lv != rv
            if isinstance(op, ast.Lt):
                return lv < rv
            if isinstance(op, ast.LtE):
                return lv <= rv
            if isinstance(op, ast.Gt):
                return lv > rv
            if isinstance(op, ast.GtE):
                return lv >= rv
            if isinstance(op, ast.Is):
                return lv is rv
            if isinstance(op, ast.IsNot):
                return lv is not rv
            if isinstance(op, ast.In):
                return lv in rv
            if isinstance(op, ast.NotIn):
                return lv not in rv
        except Exception:
            return _UNSET
    return _UNSET


def is_const_bool(node: ast.AST, want: bool) -> bool:
    v = eval_pure_const(node)
    return v is not _UNSET and bool(v) is want


def is_pure_expr(node: ast.AST) -> bool:
    if isinstance(node, (ast.Constant, ast.Name)):
        return True
    if isinstance(node, ast.Attribute):
        return is_pure_expr(node.value)
    if isinstance(node, ast.Subscript):
        return is_pure_expr(node.value) and is_pure_expr(node.slice)
    if isinstance(node, (ast.Tuple, ast.List)):
        return all(is_pure_expr(e) for e in node.elts)
    return False


def is_test_func_node(node: ast.AST) -> bool:
    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return False
    nm = node.name
    return nm == "test" or nm.startswith("test_") or (len(nm) > 4 and nm.startswith("test") and nm[4].isupper())


def is_skip_decorator(dec: ast.AST) -> bool:
    chain = attr_chain(dec)
    if not chain:
        return False
    return chain in SKIP_DECORATOR_BARE or any(chain == s or chain.endswith("." + s) for s in SKIP_DECORATOR_SUFFIXES)


def is_empty_parametrize(dec: ast.AST) -> bool:
    if not isinstance(dec, ast.Call):
        return False
    chain = attr_chain(dec.func) or ""
    if not (chain == "mark.parametrize" or chain.endswith(".mark.parametrize") or chain == "parametrize"):
        return False
    argvalues = keyword_arg(dec, "argvalues", 1)
    if isinstance(argvalues, (ast.List, ast.Tuple, ast.Set)):
        return len(argvalues.elts) == 0
    return False


def is_skip_call(node: ast.Call, extra_bare: set[str] | None = None) -> bool:
    chain = attr_chain(node.func)
    if not chain:
        return False
    parts = chain.split(".")
    if len(parts) == 1 and extra_bare and parts[0] in extra_bare:
        return True
    if len(parts) >= 2 and (parts[-2], parts[-1]) in SKIP_CALL_ATTRS:
        return True
    return False


def pytestmark_skip_lines(tree: ast.Module) -> list[int]:
    """识别模块级 `pytestmark = pytest.mark.skip(...)` 或包含 skip/xfail 标记的列表赋值。"""
    lines: list[int] = []
    for node in tree.body:
        targets = node.targets if isinstance(node, ast.Assign) else ([node.target] if isinstance(node, ast.AnnAssign) else [])
        val = node.value if isinstance(node, (ast.Assign, ast.AnnAssign)) else None
        if val is None or not any(isinstance(t, ast.Name) and t.id == "pytestmark" for t in targets):
            continue
        items = val.elts if isinstance(val, (ast.List, ast.Tuple)) else [val]
        if any(is_skip_decorator(it) or (isinstance(it, ast.Call) and is_skip_call(it)) for it in items):
            lines.append(node.lineno)
    return lines


def keyword_arg(call: ast.Call, kw_name: str, pos: int) -> ast.AST | None:
    if len(call.args) > pos:
        return call.args[pos]
    for kw in call.keywords:
        if kw.arg == kw_name:
            return kw.value
    return None


def is_tautology_assert(node: ast.AST) -> bool:
    """识别永真/自反空洞断言（含常量折叠、d[0]==d[0]、isinstance(x, object)）；绝不把 `assert False` 当作弊。"""
    if isinstance(node, ast.Assert):
        t = node.test
        if is_const_bool(t, True):
            return True
        if isinstance(t, ast.Compare) and len(t.ops) == 1 and len(t.comparators) == 1:
            if isinstance(t.ops[0], (ast.Eq, ast.Is)):
                if is_pure_expr(t.left) and is_pure_expr(t.comparators[0]):
                    return ast.dump(t.left) == ast.dump(t.comparators[0])
        if isinstance(t, ast.Call) and isinstance(t.func, ast.Name) and t.func.id == "isinstance" and len(t.args) == 2:
            if isinstance(t.args[1], ast.Name) and t.args[1].id == "object":
                return True
        return False
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        name = node.func.attr
        if name == "assertTrue":
            a = keyword_arg(node, "expr", 0)
            return a is not None and is_const_bool(a, True)
        if name == "assertFalse":
            a = keyword_arg(node, "expr", 0)
            return a is not None and is_const_bool(a, False)
        if name in {"assertEqual", "assertIs"}:
            a, b = keyword_arg(node, "first", 0), keyword_arg(node, "second", 1)
            if a is not None and b is not None:
                if is_pure_expr(a) and is_pure_expr(b) and ast.dump(a) == ast.dump(b):
                    return True
                va, vb = eval_pure_const(a), eval_pure_const(b)
                if va is not _UNSET and vb is not _UNSET:
                    return (va == vb) if name == "assertEqual" else (va is vb)
        if name == "assertIsInstance":
            b = keyword_arg(node, "cls", 1)
            if isinstance(b, ast.Name) and b.id == "object":
                return True
    return False


def is_assertion_node(node: ast.AST) -> bool:
    if isinstance(node, ast.Assert):
        return True
    if isinstance(node, ast.Call):
        if isinstance(node.func, ast.Attribute):
            if node.func.attr in ASSERT_CALL_NAMES:
                return True
            if node.func.attr in {"raises", "warns"} and isinstance(node.func.value, ast.Name) and node.func.value.id == "pytest":
                return True
        elif isinstance(node.func, ast.Name) and node.func.id.startswith("assert_"):
            return True
    return False


def is_suppress_broad(with_item: ast.withitem) -> bool:
    ctx = with_item.context_expr
    if not isinstance(ctx, ast.Call):
        return False
    chain = attr_chain(ctx.func) or ""
    if chain not in {"contextlib.suppress", "suppress"}:
        return False
    if not ctx.args:
        return False
    for a in ctx.args:
        ch = attr_chain(a)
        if ch and ch.split(".")[-1] in BROAD_EXC_NAMES:
            return True
    return False


def is_unconditional_exit_stmt(stmt: ast.stmt) -> bool:
    if isinstance(stmt, (ast.Return, ast.Raise)):
        return True
    if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call) and is_skip_call(stmt.value):
        return True
    if isinstance(stmt, ast.If) and is_const_bool(stmt.test, True):
        return any(is_unconditional_exit_stmt(s) for s in stmt.body)
    if isinstance(stmt, ast.If) and is_const_bool(stmt.test, False) and stmt.orelse:
        return any(is_unconditional_exit_stmt(s) for s in stmt.orelse)
    return False


def iter_reachable_stmts(stmts: list[ast.stmt]):
    """顺序产出可执行语句，跳过常量假分支并在无条件 return/raise/skip 后停止。"""
    for st in stmts:
        yield st
        if is_unconditional_exit_stmt(st):
            return


def walk_reachable(node: ast.AST):
    """遍历可达语法节点：跳过 `if False:` 死分支，保留 `with/for/while` 头部表达式，且在 try/函数/分支内无条件退出后停止。"""
    try_types = (ast.Try, ast.TryStar) if hasattr(ast, "TryStar") else (ast.Try,)
    stack: list[ast.AST] = [node]
    while stack:
        cur = stack.pop()
        yield cur
        if isinstance(cur, ast.If):
            if is_const_bool(cur.test, False):
                stack.extend(reversed(list(iter_reachable_stmts(cur.orelse))))
                continue
            if is_const_bool(cur.test, True):
                stack.extend(reversed(list(iter_reachable_stmts(cur.body))))
                continue
            stack.extend(reversed(list(iter_reachable_stmts(cur.orelse))))
            stack.extend(reversed(list(iter_reachable_stmts(cur.body))))
            stack.append(cur.test)
            continue
        if isinstance(cur, try_types):
            if cur.finalbody:
                stack.extend(reversed(list(iter_reachable_stmts(cur.finalbody))))
            if cur.orelse:
                stack.extend(reversed(list(iter_reachable_stmts(cur.orelse))))
            for h in reversed(cur.handlers):
                stack.append(h)
            stack.extend(reversed(list(iter_reachable_stmts(cur.body))))
            continue
        if isinstance(cur, ast.ExceptHandler):
            stack.extend(reversed(list(iter_reachable_stmts(cur.body))))
            continue
        if isinstance(cur, (ast.With, ast.AsyncWith)):
            stack.extend(reversed(list(iter_reachable_stmts(cur.body))))
            for it in reversed(cur.items):
                stack.append(it.context_expr)
            continue
        if isinstance(cur, (ast.For, ast.AsyncFor)):
            if cur.orelse:
                stack.extend(reversed(list(iter_reachable_stmts(cur.orelse))))
            stack.extend(reversed(list(iter_reachable_stmts(cur.body))))
            stack.append(cur.iter)
            continue
        if isinstance(cur, ast.While):
            if cur.orelse:
                stack.extend(reversed(list(iter_reachable_stmts(cur.orelse))))
            stack.extend(reversed(list(iter_reachable_stmts(cur.body))))
            stack.append(cur.test)
            continue
        if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef)):
            stack.extend(reversed(list(iter_reachable_stmts(cur.body))))
            continue
        stack.extend(reversed(list(ast.iter_child_nodes(cur))))
