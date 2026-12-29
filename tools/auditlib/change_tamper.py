#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""改动防作弊确定性门禁：测试删改/跳过、闸门配置改动、全局 lint 屏蔽与 TDD 旧基线红灯校验。"""

from __future__ import annotations

import fnmatch
import re
import shutil
from pathlib import Path

from .change_diff import parse_unified_diff
from .core import AuditError, CODE_EXTS, is_test_path, safe_join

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
    "ruff.toml", ".ruff.toml", ".flake8", "mypy.ini", ".mypy.ini", "pyrightconfig.json",
    "action.yml", "action.yaml", "conftest.py", "makefile", "gnumakefile", "justfile", "noxfile.py",
    ".eslintrc", ".eslintrc.js", ".eslintrc.cjs", ".eslintrc.json", ".eslintrc.yml", ".eslintrc.yaml",
    "eslint.config.js", "eslint.config.mjs", "eslint.config.cjs", "eslint.config.ts",
    "tsconfig.json", "jest.config.js", "jest.config.ts", "jest.config.mjs", "jest.config.cjs",
    "vitest.config.js", "vitest.config.ts", "biome.json", ".golangci.yml", ".golangci.yaml", "tox.ini",
    ".mocharc.js", ".mocharc.cjs", ".mocharc.json", ".mocharc.yml", ".mocharc.yaml",
}
_PACKAGE_JSON_GATE_RE = re.compile(r'"(?:scripts|jest|vitest|eslintConfig|mocha|ava|nyc|c8)"\s*:')
_GATE_SECTION_RE = re.compile(
    r"^\s*\[\s*(?:tool\.(?:pytest|ruff|mypy|coverage|pyright|pylint|bandit|flake8)\b|flake8\s*\]|pytest\s*\]|mypy\b|coverage:)",
    re.I,
)
_BLANKET_RULE_PATTERNS = (
    ("flake8_ruff_noqa", re.compile(r"#\s*(?:flake8|ruff):\s*noqa\b", re.I)),
    ("mypy_ignore_errors", re.compile(r"#\s*mypy:\s*ignore-errors\b", re.I)),
    ("pyright_ignore_all", re.compile(r"#\s*pyright:\s*ignore\s*(?:$|[#;])", re.I)),
    ("pylint_skip_file", re.compile(r"#\s*pylint:\s*skip-file\b", re.I)),
    ("bare_noqa", re.compile(r"#\s*noqa\s*(?:$|[#;])", re.I)),
    ("ts_nocheck", re.compile(r"//\s*@ts-nocheck\b", re.I)),
    ("eslint_disable_block", re.compile(r"/\*\s*eslint-disable(?!-(?:next-)?line\b)[^*]*(?:\*/|$)", re.I)),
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


def _blanket_rule_hits(line: str, rel: str = "") -> list[str]:
    stripped = _strip_quoted_strings(line, rel)
    return [kind for kind, rx in _BLANKET_RULE_PATTERNS if rx.search(stripped)]


def _strip_quoted_strings(line: str, rel: str = "") -> str:
    """移除字符串/模板字面量，同时保留真实注释与 JS 私有字段 / Rust 生命周期，避免误报与绕过。"""
    is_hash_comment_lang = not rel.lower().endswith((".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".go", ".rs", ".java", ".c", ".cpp", ".cs"))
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
        if ch == "#" and is_hash_comment_lang and line[i : i + 3] != "#![":
            out.append(line[i:])
            break
        if rel.lower().endswith(".rs") and ch == "'" and i + 1 < n and (line[i + 1].isalpha() or line[i + 1] == "_"):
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
    """识别删/改名移走测试文件、净减少测试定义/断言、跳过标记与 Python AST / 多语言词法防作弊。"""
    from .change_ast_tamper import analyze_python_test_tampering
    from .change_lex_tamper import analyze_lexical_test_tampering
    deleted: list[str] = []
    weakened: list[dict] = []
    for f in files or []:
        rel = str(f.get("path") or "")
        old_rel = str(f.get("old_path") or "")
        if f.get("is_binary"):
            continue
        if old_rel and old_rel != rel and is_test_path(old_rel) and not is_test_path(rel):
            deleted.append(old_rel)
            continue
        if not is_test_path(rel):
            continue
        if f.get("is_deleted"):
            deleted.append(rel)
            continue
        if rel.lower().endswith(".py"):
            ast_res = analyze_python_test_tampering(f, base_dir=base_dir)
            if ast_res is not None:
                weakened.extend(ast_res)
                continue
        lex_res = analyze_lexical_test_tampering(f)
        if lex_res is not None:
            weakened.extend(lex_res)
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
    try:
        p = safe_join(base_dir, rel, "闸门配置")
        if not p.is_file():
            return ""
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    except (AuditError, OSError):
        return ""
    for line in reversed(lines[: min(len(lines), old_start - 1)]):
        if line.lstrip().startswith("["):
            return line
    return ""


def _is_gate_config_file(f: dict, base_dir: Path | None = None) -> bool:
    candidates = [str(f.get("path") or ""), str(f.get("old_path") or "")]
    for raw in candidates:
        rel = raw.replace("\\", "/").lower()
        if not rel:
            continue
        if rel.startswith(".github/workflows/") and (rel.endswith(".yml") or rel.endswith(".yaml")):
            return True
        name = rel.rsplit("/", 1)[-1]
        if name in _GATE_CONFIG_NAMES:
            return True
        if name == "package.json":
            touched = list(f.get("added_lines") or []) + list(f.get("removed_lines") or [])
            if any(_PACKAGE_JSON_GATE_RE.search(str(ln.get("text") or "")) for ln in touched):
                return True
            for h in f.get("hunks") or []:
                h_ctx = [t for _, t in (h.get("lines") or [])]
                if any(_PACKAGE_JSON_GATE_RE.search(str(t)) for t in h_ctx):
                    return True
                if base_dir and int(h.get("old_start") or 0) > 1:
                    try:
                        p_pkg = safe_join(base_dir, raw, "package.json")
                        if p_pkg.is_file():
                            prev = p_pkg.read_text(encoding="utf-8", errors="replace").splitlines()[: max(0, int(h["old_start"]) - 1)]
                            depth = 0
                            for ln_txt in reversed(prev):
                                s_txt = _strip_quoted_strings(ln_txt, raw)
                                depth += s_txt.count("}") - s_txt.count("{")
                                if depth < 0 and _PACKAGE_JSON_GATE_RE.search(ln_txt):
                                    return True
                    except (AuditError, OSError):
                        pass
    pyproj_cand = next(
        (raw for raw in candidates if raw.replace("\\", "/").lower().rsplit("/", 1)[-1] in {"pyproject.toml", "setup.cfg"}),
        "",
    )
    if pyproj_cand:
        hunks = f.get("hunks") or []
        if not hunks:
            for ln in list(f.get("added_lines") or []) + list(f.get("removed_lines") or []):
                if _GATE_SECTION_RE.match(ln.get("text") or ""):
                    return True
            return False
        for h in hunks:
            active_sec = str(h.get("header") or "")
            if not active_sec.lstrip().startswith("["):
                active_sec = _resolve_section_from_file(base_dir, pyproj_cand, int(h.get("old_start") or 0))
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
            old_rel = str(f.get("old_path") or "").replace("\\", "/")
            all_auth = allow_gate_config or (
                allowed_paths and _match_allowed(rel, allowed_paths)
                and (not old_rel or old_rel == rel or _match_allowed(old_rel, allowed_paths))
            )
            if all_auth:
                authorized_configs.append(rel)
            else:
                old_hit = old_rel and old_rel != rel and _is_gate_config_file(
                    {"path": old_rel, "added_lines": f.get("added_lines"), "removed_lines": f.get("removed_lines"), "hunks": f.get("hunks")},
                    base_dir=base_dir,
                )
                gate_configs.append(old_rel if old_hit else rel)
        if f.get("is_binary") or is_test_path(rel) or Path(rel).suffix.lower() not in CODE_EXTS:
            continue
        adds = f.get("added_lines") or []
        rems = f.get("removed_lines") or []
        add_counts: Counter = Counter()
        rem_counts: Counter = Counter()
        add_lines_by_kind: dict[str, list] = {}
        for x in adds:
            for kind in _blanket_rule_hits(x.get("text") or "", rel):
                add_counts[kind] += 1
                add_lines_by_kind.setdefault(kind, []).append(x.get("line_no"))
        for x in rems:
            for kind in _blanket_rule_hits(x.get("text") or "", rel):
                rem_counts[kind] += 1
        net_kinds = [k for k, cnt in add_counts.items() if cnt > rem_counts.get(k, 0)]
        if net_kinds:
            net_add = sum(add_counts[k] - rem_counts.get(k, 0) for k in net_kinds)
            hit_lines = sorted({ln for k in net_kinds for ln in add_lines_by_kind.get(k, []) if ln is not None})
            blanket.append({"path": rel, "kinds": sorted(net_kinds), "added": net_add, "removed": sum(rem_counts[k] for k in net_kinds), "lines": hit_lines[:10]})
        t_adds = [x for x in adds if _TARGETED_SUPPRESS_RE.search(_strip_quoted_strings(x.get("text") or "", rel))]
        t_rems = [x for x in rems if _TARGETED_SUPPRESS_RE.search(_strip_quoted_strings(x.get("text") or "", rel))]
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


from .change_tdd import extract_test_only_diff, run_tdd_baseline_check  # noqa: E402,F401
