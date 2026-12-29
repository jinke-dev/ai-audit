#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""改动防作弊确定性门禁：测试删改/跳过、闸门配置改动、全局 lint 屏蔽与 TDD 旧基线红灯校验。"""

from __future__ import annotations

import fnmatch
import re
import shutil
from pathlib import Path

from .change_diff import parse_unified_diff
from .core import AuditError, CODE_EXTS, is_test_path

_ASSERT_LINE_RE = re.compile(
    r"^\s*(?:assert(?:\s|\()|self\.assert\w*|expect\s*\(|assert\.\w+\s*\(|require\.\w+\s*\(|"
    r"t\.(?:Error|Errorf|Fatal|Fatalf)\s*\(|assert(?:Equals|True|False|NotEquals|Null|NotNull|Throws)\w*\s*\(|"
    r"Assertions\.\w+\s*\(|assert(?:_eq|_ne)?!)",
    re.I,
)
_TEST_DEF_LINE_RE = re.compile(
    r"^\s*(?:def\s+test_|func\s+Test|(?:async\s+)?(?:test|it|describe)\s*\(|@Test\b|#\[test\])",
    re.I,
)
_PURE_COMMENT_RE = re.compile(r"^\s*(?:#(?!\s*\[)|//|\*)")
_TEST_SKIP_RE = re.compile(
    r"^\s*(?:"
    r"@\s*(?:(?:pytest\.)?mark\.(?:skip|skipif|xfail)|unittest\.(?:skip|skipIf|skipUnless|expectedFailure)|(?:skip|skipIf|skipUnless))\b|"
    r"(?:if\b[^:]+:\s*)?(?:pytest\.(?:skip|xfail|importorskip)|self\.skipTest)\s*\(|"
    r"(?:(?:test|it|describe)\.(?:skip|todo|only|fixme)|xit|xtest|xdescribe|fit|fdescribe)\s*\(|"
    r"(?:if\b[^{]+\{\s*)?t\.(?:Skip|Skipf|SkipNow)\s*\(|"
    r"@(?:Disabled|Ignore)\b|"
    r"#\s*\[\s*ignore\b"
    r")",
)

_GATE_CONFIG_NAMES = {
    ".gitlab-ci.yml", ".pre-commit-config.yaml", "pytest.ini", ".coveragerc",
    "ruff.toml", ".ruff.toml", ".flake8", "mypy.ini", ".mypy.ini",
    ".eslintrc", ".eslintrc.js", ".eslintrc.cjs", ".eslintrc.json", ".eslintrc.yml", ".eslintrc.yaml",
    "eslint.config.js", "eslint.config.mjs", "eslint.config.cjs", "eslint.config.ts",
    "tsconfig.json", "jest.config.js", "jest.config.ts", "jest.config.mjs", "jest.config.cjs",
    "vitest.config.js", "vitest.config.ts", "biome.json", ".golangci.yml", ".golangci.yaml", "tox.ini",
}
_GATE_SECTION_RE = re.compile(
    r"^\s*\[\s*(?:tool\.(?:pytest|ruff|mypy|coverage)\b|flake8\s*\]|pytest\s*\]|mypy\b|coverage:)",
    re.I,
)
_BLANKET_RULE_PATTERNS = (
    ("flake8_ruff_noqa", re.compile(r"#\s*(?:flake8|ruff):\s*noqa\b", re.I)),
    ("mypy_ignore_errors", re.compile(r"#\s*mypy:\s*ignore-errors\b", re.I)),
    ("pylint_skip_file", re.compile(r"#\s*pylint:\s*skip-file\b", re.I)),
    ("bare_noqa", re.compile(r"#\s*noqa\s*(?:$|[#;])", re.I)),
    ("ts_nocheck", re.compile(r"//\s*@ts-nocheck\b", re.I)),
    ("eslint_disable_block", re.compile(r"/\*\s*eslint-disable(?:\s+--[^*]*)?\s*\*/", re.I)),
    ("rust_allow_all", re.compile(r"#!\s*\[\s*allow\s*\(\s*(?:warnings|clippy::all)\s*\)\s*\]", re.I)),
    ("go_nolint", re.compile(r"//\s*nolint\s*(?:$|//)", re.I)),
)
_TARGETED_SUPPRESS_RE = re.compile(
    r"(?:"
    r"#\s*noqa:\s*[A-Za-z0-9_,\s-]+|"
    r"#\s*type:\s*ignore\b|"
    r"//\s*eslint-disable-(?:next-)?line\b|"
    r"//\s*@ts-(?:ignore|expect-error)\b|"
    r"//\s*nolint:[A-Za-z0-9_,-]+"
    r")",
    re.I,
)


def _match_allowed(rel: str, patterns: list[str]) -> bool:
    for raw in patterns:
        pat = str(raw).strip().replace("\\", "/")
        if not pat:
            continue
        if pat.endswith("/"):
            if rel.startswith(pat):
                return True
        elif rel == pat or fnmatch.fnmatch(rel, pat):
            return True
    return False


def _blanket_rule_hits(line: str) -> list[str]:
    stripped = _strip_quoted_strings(line)
    return [kind for kind, rx in _BLANKET_RULE_PATTERNS if rx.search(stripped)]


def _strip_quoted_strings(line: str) -> str:
    """移除字符串/模板字面量，同时保留真实注释与 Rust 生命周期，避免误报与绕过。"""
    out: list[str] = []
    i, n = 0, len(line)
    while i < n:
        ch = line[i]
        if ch == "/" and i + 1 < n and line[i + 1] == "*":
            end = line.find("*/", i + 2)
            if end == -1:
                out.append(line[i:])
                break
            out.append(line[i : end + 2])
            i = end + 2
            continue
        if ch == "/" and i + 1 < n and line[i + 1] == "/":
            out.append(line[i:])
            break
        if ch == "#" and line[i : i + 3] != "#![":
            out.append(line[i:])
            break
        if ch == "'" and i + 1 < n and (line[i + 1].isalpha() or line[i + 1] == "_"):
            # Rust 生命周期如 'a / 'static：单引号后不是单字符字面量闭合 '
            if i + 2 >= n or (line[i + 2] != "'" and not (line[i + 1] == "\\" and i + 3 < n and line[i + 3] == "'")):
                out.append(ch)
                i += 1
                continue
        if ch in ("'", '"', "`"):
            quote = line[i : i + 3] if ch in ("'", '"') and line[i : i + 3] == ch * 3 else ch
            qlen = len(quote)
            i += qlen
            while i < n:
                if line[i] == "\\":
                    i += 2
                    continue
                if line[i : i + qlen] == quote:
                    i += qlen
                    break
                i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _test_tampering_cues(files: list[dict], base_dir: Path | None = None) -> dict:
    """识别删测试文件、净减少测试定义/断言、跳过标记与 Python AST 级空洞断言/吞错/空壳/提前 return。"""
    from .change_ast_tamper import analyze_python_test_tampering
    deleted: list[str] = []
    weakened: list[dict] = []
    for f in files or []:
        rel = f.get("path") or ""
        if f.get("is_binary") or not is_test_path(rel):
            continue
        if f.get("is_deleted"):
            deleted.append(rel)
            continue
        if rel.lower().endswith(".py"):
            ast_res = analyze_python_test_tampering(f, base_dir=base_dir)
            if ast_res is not None:
                weakened.extend(ast_res)
                continue
        adds = f.get("added_lines") or []
        rems = f.get("removed_lines") or []
        a_t = sum(1 for x in adds if _TEST_DEF_LINE_RE.match(x.get("text") or ""))
        r_t = sum(1 for x in rems if _TEST_DEF_LINE_RE.match(x.get("text") or ""))
        a_a = sum(1 for x in adds if _ASSERT_LINE_RE.match(x.get("text") or ""))
        r_a = sum(1 for x in rems if _ASSERT_LINE_RE.match(x.get("text") or ""))
        skip_adds = [x for x in adds if not _PURE_COMMENT_RE.match(x.get("text") or "") and _TEST_SKIP_RE.match(x.get("text") or "")]
        skip_rems = [x for x in rems if not _PURE_COMMENT_RE.match(x.get("text") or "") and _TEST_SKIP_RE.match(x.get("text") or "")]
        if r_t > a_t:
            weakened.append({"path": rel, "kind": "fewer_tests", "removed_tests": r_t, "added_tests": a_t})
        if r_a > a_a:
            weakened.append({"path": rel, "kind": "fewer_assertions", "removed_asserts": r_a, "added_asserts": a_a})
        if len(skip_adds) > len(skip_rems):
            weakened.append({
                "path": rel, "kind": "added_test_skips",
                "added_skips": len(skip_adds), "removed_skips": len(skip_rems),
                "lines": [x.get("line_no") for x in skip_adds[:10]],
            })
    return {"deleted_test_files": deleted, "weakened_test_files": weakened, "count": len(deleted) + len(weakened)}


def _resolve_section_from_file(base_dir: Path | None, rel: str, old_start: int) -> str:
    if not base_dir or old_start <= 1:
        return ""
    p = base_dir / rel
    if not p.is_file():
        return ""
    try:
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    for line in reversed(lines[: min(len(lines), old_start - 1)]):
        if line.lstrip().startswith("["):
            return line
    return ""


def _is_gate_config_file(f: dict, base_dir: Path | None = None) -> bool:
    rel = str(f.get("path") or "").replace("\\", "/").lower()
    if not rel:
        return False
    if rel.startswith(".github/workflows/") and (rel.endswith(".yml") or rel.endswith(".yaml")):
        return True
    name = rel.rsplit("/", 1)[-1]
    if name in _GATE_CONFIG_NAMES:
        return True
    if name in {"pyproject.toml", "setup.cfg"}:
        hunks = f.get("hunks") or []
        if not hunks:
            for ln in list(f.get("added_lines") or []) + list(f.get("removed_lines") or []):
                if _GATE_SECTION_RE.match(ln.get("text") or ""):
                    return True
            return False
        for h in hunks:
            active_sec = str(h.get("header") or "")
            if not active_sec.lstrip().startswith("["):
                active_sec = _resolve_section_from_file(base_dir, str(f.get("path") or ""), int(h.get("old_start") or 0))
            for tag, text in h.get("lines") or []:
                is_sec = text.lstrip().startswith("[")
                if tag == " ":
                    if is_sec:
                        active_sec = text
                elif tag == "+":
                    if is_sec:
                        active_sec = text
                        if _GATE_SECTION_RE.match(text):
                            return True
                    elif _GATE_SECTION_RE.match(active_sec):
                        return True
                elif tag == "-":
                    if (is_sec and _GATE_SECTION_RE.match(text)) or _GATE_SECTION_RE.match(active_sec):
                        return True
    return False


def detect_gate_tampering(files: list[dict], allowed_paths: list[str] | None = None,
                          allow_gate_config: bool = False, base_dir: Path | None = None) -> dict:
    """识别改动 CI/linter/测试配置以及非测试源码中新增的全局/文件级 lint 屏蔽（按规则种类分别计净增，防跨规则抵消）。"""
    from collections import Counter
    gate_configs: list[str] = []
    authorized_configs: list[str] = []
    blanket: list[dict] = []
    targeted: list[dict] = []

    for f in files or []:
        rel = str(f.get("path") or "").replace("\\", "/")
        if not rel:
            continue
        if _is_gate_config_file(f, base_dir=base_dir):
            if allow_gate_config or (allowed_paths and _match_allowed(rel, allowed_paths)):
                authorized_configs.append(rel)
            else:
                gate_configs.append(rel)
        if f.get("is_binary") or is_test_path(rel) or Path(rel).suffix.lower() not in CODE_EXTS:
            continue
        adds = f.get("added_lines") or []
        rems = f.get("removed_lines") or []
        add_counts: Counter = Counter()
        rem_counts: Counter = Counter()
        add_lines_by_kind: dict[str, list] = {}
        for x in adds:
            for kind in _blanket_rule_hits(x.get("text") or ""):
                add_counts[kind] += 1
                add_lines_by_kind.setdefault(kind, []).append(x.get("line_no"))
        for x in rems:
            for kind in _blanket_rule_hits(x.get("text") or ""):
                rem_counts[kind] += 1
        net_kinds = [k for k, cnt in add_counts.items() if cnt > rem_counts.get(k, 0)]
        if net_kinds:
            net_add = sum(add_counts[k] - rem_counts.get(k, 0) for k in net_kinds)
            hit_lines = sorted({ln for k in net_kinds for ln in add_lines_by_kind.get(k, []) if ln is not None})
            blanket.append({"path": rel, "kinds": sorted(net_kinds), "added": net_add, "removed": sum(rem_counts[k] for k in net_kinds), "lines": hit_lines[:10]})
        t_adds = [x for x in adds if _TARGETED_SUPPRESS_RE.search(_strip_quoted_strings(x.get("text") or ""))]
        t_rems = [x for x in rems if _TARGETED_SUPPRESS_RE.search(_strip_quoted_strings(x.get("text") or ""))]
        if len(t_adds) > len(t_rems):
            targeted.append({"path": rel, "added": len(t_adds), "removed": len(t_rems), "lines": [x.get("line_no") for x in t_adds[:10]]})

    return {
        "gate_config_files": gate_configs,
        "authorized_gate_config_files": authorized_configs,
        "blanket_linter_disables": blanket,
        "targeted_suppressions": targeted,
        "targeted_suppressions_count": sum(t["added"] - t["removed"] for t in targeted),
        "count": len(gate_configs) + len(blanket),
    }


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
    new_ids = sorted(t_ids - b_ids)
    new_pkgs = sorted(t_pkgs - b_pkgs)
    cnt_worse = b_cnt is not None and t_cnt is not None and t_cnt > b_cnt
    failed_on_before = bool(new_ids or new_pkgs or (b_exit == 0 and t_exit not in (0, None)) or cnt_worse)
    return {
        "requested": True, "applicable": True, "test_files": test_paths,
        "tdd_exit_code": t_exit, "tdd_new_failed_ids": new_ids[:20],
        "tdd_new_failed_packages": new_pkgs[:20], "failed_on_before": failed_on_before,
        "passed": failed_on_before, "duration_ms": tdd_step.get("duration_ms"),
    }
