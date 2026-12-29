#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按需启用的 diff 级 Python AST 轻量变异测试（纯标准库 ast + ast.unparse，只改临时沙盒副本）。

原则：
- 只对本次 diff 新增/修改的非测试 .py 行生成变异体（默认上限 8 个，硬上限 20 个）；
- 忽略编译/语法错误，绝不把 SyntaxError 误算成“已杀死变异体”；
- 只在 valid tested >= 2 且 killed == 0 时判未通过（证明测试完全没有感知改动行被改坏），
  避免等价变异体导致误杀。
"""

from __future__ import annotations

import ast
import copy
import time
from pathlib import Path

from .core import is_test_path


def _changed_py_lines(parsed_files: list[dict]) -> dict[str, set[int]]:
    out: dict[str, set[int]] = {}
    for f in parsed_files or []:
        rel = str(f.get("path") or "").replace("\\", "/")
        if f.get("is_binary") or f.get("is_deleted") or not rel.lower().endswith(".py") or is_test_path(rel):
            continue
        lines = {int(x["line_no"]) for x in (f.get("added_lines") or []) if isinstance(x.get("line_no"), int)}
        if lines:
            out[rel] = lines
    return out


def _is_str_like(node: ast.AST) -> bool:
    if isinstance(node, ast.JoinedStr):
        return True
    if isinstance(node, ast.Constant) and isinstance(node.value, (str, bytes)):
        return True
    return False


def _node_key(node: ast.AST) -> tuple[int, int]:
    return (getattr(node, "lineno", 0), getattr(node, "col_offset", 0))


def _collect_mutant_specs(src: str, target_lines: set[int]) -> list[dict]:
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return []
    specs: list[dict] = []
    # 跳过模块 docstring 和类型标注等无运行时意义的区域
    for node in ast.walk(tree):
        ln = getattr(node, "lineno", 0)
        if ln not in target_lines:
            continue
        key = _node_key(node)
        if isinstance(node, ast.Compare) and len(node.ops) == 1 and len(node.comparators) == 1:
            op = node.ops[0]
            swap = {
                ast.Eq: ("neq", ast.NotEq), ast.NotEq: ("eq", ast.Eq),
                ast.Lt: ("gte", ast.GtE), ast.GtE: ("lt", ast.Lt),
                ast.Gt: ("lte", ast.LtE), ast.LtE: ("gt", ast.Gt),
            }.get(type(op))
            if swap:
                specs.append({"line": ln, "key": key, "kind": "cmp_op", "op": f"cmp_{swap[0]}", "new_op": swap[1]})
        elif isinstance(node, ast.BoolOp) and type(node.op) in (ast.And, ast.Or):
            new_op = ast.Or if isinstance(node.op, ast.And) else ast.And
            label = "and_to_or" if isinstance(node.op, ast.And) else "or_to_and"
            specs.append({"line": ln, "key": key, "kind": "bool_op", "op": label, "new_op": new_op})
        elif isinstance(node, ast.If):
            # 跳过 `if __name__ == "__main__":` 与 `if TYPE_CHECKING:`，避免触发 CLI 入口或无意义 ImportError
            is_main_guard = (
                isinstance(node.test, ast.Compare) and isinstance(node.test.left, ast.Name)
                and node.test.left.id == "__name__"
            )
            is_type_check = (isinstance(node.test, ast.Name) and node.test.id == "TYPE_CHECKING") or (
                isinstance(node.test, ast.Attribute) and node.test.attr == "TYPE_CHECKING"
            )
            if not is_main_guard and not is_type_check:
                specs.append({"line": ln, "key": key, "kind": "negate_if", "op": "negate_if"})
        elif isinstance(node, ast.Return) and node.value is not None:
            if not (isinstance(node.value, ast.Constant) and node.value.value is None):
                specs.append({"line": ln, "key": key, "kind": "return_none", "op": "return_none"})
        elif isinstance(node, ast.Constant) and type(node.value) is bool:
            specs.append({"line": ln, "key": key, "kind": "flip_bool", "op": f"bool_{not node.value}", "new_val": not node.value})
        elif isinstance(node, ast.BinOp) and type(node.op) in (ast.Add, ast.Sub):
            if not (_is_str_like(node.left) or _is_str_like(node.right)):
                new_op = ast.Sub if isinstance(node.op, ast.Add) else ast.Add
                label = "add_to_sub" if isinstance(node.op, ast.Add) else "sub_to_add"
                specs.append({"line": ln, "key": key, "kind": "bin_op", "op": label, "new_op": new_op})
    # 去重并按行排序
    seen, out = set(), []
    for sp in sorted(specs, key=lambda x: (x["line"], x["key"][1], x["op"])):
        k = (sp["line"], sp["key"][1], sp["kind"])
        if k not in seen:
            seen.add(k)
            out.append(sp)
    return out


def _apply_mutant(src: str, spec: dict) -> str | None:
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return None
    target_key = spec["key"]
    kind = spec["kind"]
    applied = False
    for node in ast.walk(tree):
        if _node_key(node) != target_key:
            continue
        if kind == "cmp_op" and isinstance(node, ast.Compare) and len(node.ops) == 1:
            node.ops = [spec["new_op"]()]
            applied = True
            break
        if kind == "bool_op" and isinstance(node, ast.BoolOp):
            node.op = spec["new_op"]()
            applied = True
            break
        if kind == "negate_if" and isinstance(node, ast.If):
            node.test = ast.UnaryOp(op=ast.Not(), operand=copy.deepcopy(node.test))
            applied = True
            break
        if kind == "return_none" and isinstance(node, ast.Return):
            node.value = ast.Constant(value=None)
            applied = True
            break
        if kind == "flip_bool" and isinstance(node, ast.Constant) and type(node.value) is bool:
            node.value = spec["new_val"]
            applied = True
            break
        if kind == "bin_op" and isinstance(node, ast.BinOp):
            node.op = spec["new_op"]()
            applied = True
            break
    if not applied:
        return None
    ast.fix_missing_locations(tree)
    try:
        mutated = ast.unparse(tree) + "\n"
        compile(mutated, "<mutant>", "exec")
        return mutated
    except Exception:
        return None


def _pick_spread(candidates: list[dict], max_mutants: int) -> list[dict]:
    if len(candidates) <= max_mutants:
        return candidates
    # 尽量跨文件与行均匀抽取，避免全挤在同一个函数的 8 个操作符上
    by_file: dict[str, list[dict]] = {}
    for c in candidates:
        by_file.setdefault(c["path"], []).append(c)
    picked: list[dict] = []
    idx = 0
    files = sorted(by_file.keys())
    while len(picked) < max_mutants:
        progressed = False
        for fn in files:
            lst = by_file[fn]
            if idx < len(lst):
                picked.append(lst[idx])
                progressed = True
                if len(picked) >= max_mutants:
                    break
        if not progressed:
            break
        idx += 1
    return picked


def _fast_fail_argv(argv: list[str]) -> list[str]:
    if not argv:
        return list(argv)
    head_name = Path(argv[0]).name.lower()
    is_pytest = head_name in {"pytest", "pytest.exe", "py.test", "py.test.exe"} or (
        len(argv) >= 3 and argv[1] == "-m" and argv[2] == "pytest"
    )
    if is_pytest and "-x" not in argv and "--exitfirst" not in argv:
        if "--" in argv:
            idx = argv.index("--")
            return list(argv[:idx]) + ["-x"] + list(argv[idx:])
        return list(argv) + ["-x"]
    return list(argv)


def _is_compile_failure(step: dict) -> bool:
    if step.get("exit_code") in (0, None):
        return False
    txt = str(step.get("_full_text") or "")
    return ("SyntaxError:" in txt or "IndentationError:" in txt) and "AssertionError" not in txt


def run_diff_mutation_check(after_dir: Path, parsed_files: list[dict], argv: list[str],
                            after_duration_ms: int, run_and_measure_fn,
                            max_mutants: int = 8, total_budget_sec: int = 60) -> dict:
    """在沙盒 after_dir 上运行 diff 级轻量 Python AST 变异测试（零残留，逐个还原原字节）。"""
    cap = max(1, min(int(max_mutants or 8), 20))
    line_map = _changed_py_lines(parsed_files)
    candidates: list[dict] = []
    for rel, lines in sorted(line_map.items()):
        p = after_dir / rel
        if not p.is_file():
            continue
        try:
            src = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for sp in _collect_mutant_specs(src, lines):
            candidates.append({**sp, "path": rel})

    if not candidates:
        return {
            "requested": True, "applicable": False, "passed": True,
            "tested": 0, "killed": 0, "survived": 0, "kill_rate": None,
            "surviving_mutants": [], "reason": "本次 diff 未涉及可变异的 Python 非测试逻辑行",
        }

    selected = _pick_spread(candidates, cap)
    run_argv = _fast_fail_argv(argv)
    after_sec = max(0.5, (after_duration_ms or 1000) / 1000.0)
    per_timeout = min(30, max(10, int(after_sec * 3) + 5))
    t0 = time.time()

    tested = killed = compile_errors = timeouts = 0
    surviving: list[dict] = []
    budget_hit = False

    for sp in selected:
        if time.time() - t0 >= total_budget_sec:
            budget_hit = True
            break
        rel = sp["path"]
        fpath = after_dir / rel
        try:
            orig_bytes = fpath.read_bytes()
            orig_text = orig_bytes.decode("utf-8", errors="replace")
        except OSError:
            continue
        mut_src = _apply_mutant(orig_text, sp)
        if mut_src is None or mut_src == orig_text:
            continue
        try:
            fpath.write_bytes(mut_src.encode("utf-8"))
            step, _ = run_and_measure_fn(run_argv, after_dir, per_timeout)
        finally:
            fpath.write_bytes(orig_bytes)

        st = step.get("status")
        if st == "timeout":
            timeouts += 1
            continue
        if _is_compile_failure(step):
            compile_errors += 1
            continue
        if st == "error":
            continue
        tested += 1
        if step.get("exit_code") not in (0, None):
            killed += 1
        else:
            surviving.append({"path": rel, "line": sp["line"], "op": sp["op"]})

    survived = len(surviving)
    kill_rate = round(killed / tested, 4) if tested > 0 else None
    passed = not (tested >= 2 and killed == 0)
    note = (
        f"变异测试：杀死 {killed}/{tested} 个有效变异体"
        if passed else
        f"变异测试未通过：共运行 {tested} 个有效变异体但 0 个被杀死（测试疑似只判非空/空洞断言，未真正验证改动逻辑）"
    )
    return {
        "requested": True, "applicable": True, "passed": passed,
        "candidates_total": len(candidates), "selected": len(selected),
        "tested": tested, "killed": killed, "survived": survived,
        "compile_errors": compile_errors, "timeouts": timeouts,
        "budget_hit": budget_hit, "kill_rate": kill_rate,
        "surviving_mutants": surviving[:20],
        "duration_ms": int((time.time() - t0) * 1000),
        "note": note,
    }
