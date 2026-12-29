#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""JS/TS/Go/Rust 测试文件词法与花括号级防篡改检测（纯标准库，零外部解析器依赖）。"""

from __future__ import annotations

import re

_JS_EXTS = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs")
_RUST_EXTS = (".rs",)
_GO_EXTS = (".go",)

_JS_TEST_DEF_RE = re.compile(r"(?<!\.)\b(?:(?:test|it)(?:\.(?:each|concurrent|serial))?|Deno\.test)\s*(?:\(|`)")
_GO_TEST_DEF_RE = re.compile(r"\bfunc\s+Test[A-Z0-9_]\w*\s*\(|\bt\.Run\s*\(")
_RUST_TEST_ATTR_RE = re.compile(r"#\s*\[\s*(?:tokio::|async_std::|actix_rt::)?(?:test|rstest)\b")

_JS_ASSERT_RE = re.compile(r"\b(?:await\s+)?expect\s*\(|\bassert(?:\.(?:ok|equal|strictEqual|deepStrictEqual|deepEqual|notEqual|notStrictEqual|throws|rejects|match|fail))?\s*\(")
_GO_ASSERT_RE = re.compile(r"\bt\.(?:Error|Errorf|Fatal|Fatalf|Fail|FailNow)\s*\(|\b(?:assert|require)\.\w+\s*\(")
_RUST_ASSERT_RE = re.compile(r"\bassert(?:_eq|_ne)?!\s*\(")

_JS_SKIP_RE = re.compile(r"\b(?:(?:test|it|describe)\.(?:skip|todo|only|fixme)|xit|xtest|xdescribe|fit|fdescribe)\s*\(")
_GO_SKIP_RE = re.compile(r"\bt\.(?:Skip|Skipf|SkipNow)\s*\(")
_RUST_SKIP_RE = re.compile(r"#\s*\[\s*(?:ignore\b|cfg\s*\(\s*any\s*\(\s*\)\s*\))")

_JS_TAUT_RE = re.compile(
    r"\bexpect\s*\(\s*(true|false|null|undefined|\d+|'[^']*'|\"[^\"]*\")\s*\)\s*\.\s*(?:toBe|toEqual|toStrictEqual)\s*\(\s*\1\s*\)|"
    r"\bexpect\s*\(\s*true\s*\)\s*\.\s*toBeTruthy\s*\(\s*\)|"
    r"\bassert\.(?:ok|strictEqual|equal)\s*\(\s*true\s*(?:,\s*true\s*)?\)"
)
_RUST_TAUT_RE = re.compile(
    r"\bassert!\s*\(\s*true\s*\)|"
    r"\bassert_eq!\s*\(\s*([A-Za-z0-9_.'\"]+)\s*,\s*\1\s*\)"
)


def _strip_comments_keep_lines(code: str, keep_strings: bool = True, lang: str = "js") -> str:
    """移除 // 与 /* */ 注释（保留换行以便定位行号）；keep_strings=False 时字符串内容替换为空格以便花括号配对。"""
    out: list[str] = []
    i, n = 0, len(code)
    while i < n:
        ch = code[i]
        nxt = code[i + 1] if i + 1 < n else ""
        if ch == "/" and nxt == "/":
            i += 2
            while i < n and code[i] != "\n":
                i += 1
            continue
        if ch == "/" and nxt == "*":
            i += 2
            while i + 1 < n and not (code[i] == "*" and code[i + 1] == "/"):
                if code[i] == "\n":
                    out.append("\n")
                i += 1
            i += 2
            continue
        if ch in ('"', "'", "`"):
            # 仅在 Rust 中跳过生命周期语法（如 'a / 'static），避免 JS 单引号字符串 'suite' 被误吞
            if lang == "rust" and ch == "'" and i + 1 < n and (code[i + 1].isalpha() or code[i + 1] == "_"):
                if i + 2 >= n or (code[i + 2] != "'" and not (code[i + 1] == "\\" and i + 3 < n and code[i + 3] == "'")):
                    out.append(ch)
                    i += 1
                    continue
            q = ch
            out.append(q if keep_strings else " ")
            i += 1
            while i < n:
                c = code[i]
                if c == "\\" and i + 1 < n:
                    if keep_strings:
                        out.append(c)
                        out.append(code[i + 1])
                    else:
                        out.append("\n" if code[i + 1] == "\n" else "  ")
                    i += 2
                    continue
                if c == "\n":
                    out.append("\n")
                else:
                    out.append(c if keep_strings else " ")
                i += 1
                if c == q:
                    break
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _match_brace_block(text: str, open_idx: int) -> tuple[str, int]:
    depth = 0
    for i in range(open_idx, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[open_idx + 1 : i], i
    return "", -1


def _detect_lang(rel: str) -> str | None:
    low = rel.lower()
    if low.endswith(_JS_EXTS):
        return "js"
    if low.endswith(_GO_EXTS):
        return "go"
    if low.endswith(_RUST_EXTS):
        return "rust"
    return None


def _line_of(text: str, idx: int) -> int:
    return text.count("\n", 0, idx) + 1


def _structural_cues(lang: str, cleaned: str, raw_added_text: str, assert_re: re.Pattern) -> dict:
    empty_lines: list[int] = []
    swallow_lines: list[int] = []
    early_ret_lines: list[int] = []
    taut_lines: list[int] = []
    brace_safe = _strip_comments_keep_lines(raw_added_text, keep_strings=False, lang=lang)

    taut_re = _JS_TAUT_RE if lang == "js" else (_RUST_TAUT_RE if lang == "rust" else None)
    if taut_re:
        for m in taut_re.finditer(cleaned):
            taut_lines.append(_line_of(cleaned, m.start()))

    if lang == "js":
        hdr_re = re.compile(
            r"\b(?:test|it|Deno\.test)\s*\(\s*(?:`[^`]*`|'[^']*'|\"[^\"]*\")\s*,\s*(?:async\s+)?(?:\([^)]*\)|[A-Za-z_$][\w$]*)\s*=>\s*\{|"
            r"\b(?:test|it|Deno\.test)\s*\([^,]+,\s*(?:async\s+)?function[^{]*\{"
        )
    elif lang == "go":
        hdr_re = re.compile(r"\bfunc\s+Test[A-Z0-9_]\w*\s*\([^)]*\)\s*\{|\bt\.Run\s*\([^)]*func\s*\([^)]*\)\s*\{")
    else:
        hdr_re = re.compile(r"#\s*\[\s*(?:tokio::|async_std::|actix_rt::)?(?:test|rstest)\b[^\]]*\]\s*(?:async\s+)?fn\s+\w+\s*\([^)]*\)(?:\s*->[^{]+)?\s*\{")

    for m in hdr_re.finditer(cleaned):
        bopen = m.end() - 1
        # 用去字符串后的等价文本做花括号匹配，防止字符串里的 `}` 干扰闭合
        if bopen >= len(brace_safe) or brace_safe[bopen] != "{":
            body, end_idx = _match_brace_block(cleaned, bopen)
            use_txt = cleaned
        else:
            body, end_idx = _match_brace_block(brace_safe, bopen)
            use_txt = brace_safe
        if end_idx == -1:
            continue
        if not body.strip():
            empty_lines.append(_line_of(use_txt, m.start()))
            continue
        # 仅检测函数体顶层（花括号深度 0）的提前 return，避免误伤 `if (!ok) { return; }` 卫语句
        depth = 0
        for lm in re.finditer(r"[^\n]+", body):
            line_s = lm.group(0)
            if depth == 0 and re.match(r"^\s*return\s*(?:;|$)", line_s):
                if assert_re.search(body[lm.end() :]):
                    early_ret_lines.append(_line_of(use_txt, bopen + 1 + lm.start()))
                    break
            depth += line_s.count("{") - line_s.count("}")

    if lang == "js":
        for m in re.finditer(r"\btry\s*\{", brace_safe):
            tbody, tend = _match_brace_block(brace_safe, m.end() - 1)
            if tend == -1 or not assert_re.search(tbody):
                continue
            tail = brace_safe[tend + 1 : tend + 120]
            cm = re.match(r"\s*catch\s*(?:\([^)]*\))?\s*\{", tail)
            if cm:
                cbody, cend = _match_brace_block(tail, cm.end() - 1)
                if cend != -1 and not re.search(r"\bthrow\b", cbody) and not assert_re.search(cbody):
                    swallow_lines.append(_line_of(brace_safe, m.start()))

    return {
        "empty": sorted(set(empty_lines)),
        "swallow": sorted(set(swallow_lines)),
        "early_ret": sorted(set(early_ret_lines)),
        "taut": sorted(set(taut_lines)),
    }


def analyze_lexical_test_tampering(f: dict) -> list[dict] | None:
    """分析 JS/TS/Go/Rust 测试文件 diff 改动，返回防篡改命中列表；不支持后缀返回 None。"""
    rel = str(f.get("path") or "")
    lang = _detect_lang(rel)
    if lang is None:
        return None
    test_re = _JS_TEST_DEF_RE if lang == "js" else (_GO_TEST_DEF_RE if lang == "go" else _RUST_TEST_ATTR_RE)
    assert_re = _JS_ASSERT_RE if lang == "js" else (_GO_ASSERT_RE if lang == "go" else _RUST_ASSERT_RE)
    skip_re = _JS_SKIP_RE if lang == "js" else (_GO_SKIP_RE if lang == "go" else _RUST_SKIP_RE)

    add_rows = f.get("added_lines") or []
    rem_rows = f.get("removed_lines") or []
    add_text = "\n".join(str(x.get("text") or "") for x in add_rows)
    rem_text = "\n".join(str(x.get("text") or "") for x in rem_rows)
    add_clean = _strip_comments_keep_lines(add_text, lang=lang)
    rem_clean = _strip_comments_keep_lines(rem_text, lang=lang)

    a_t = len(test_re.findall(add_clean))
    r_t = len(test_re.findall(rem_clean))
    a_a = len(assert_re.findall(add_clean))
    r_a = len(assert_re.findall(rem_clean))
    a_s = len(skip_re.findall(add_clean))
    r_s = len(skip_re.findall(rem_clean))

    out: list[dict] = []
    if r_t > a_t:
        out.append({"path": rel, "kind": "fewer_tests", "removed_tests": r_t, "added_tests": a_t, "engine": f"lex-{lang}"})
    if r_a > a_a:
        out.append({"path": rel, "kind": "fewer_assertions", "removed_asserts": r_a, "added_asserts": a_a, "engine": f"lex-{lang}"})
    if a_s > r_s:
        skip_lines = [x.get("line_no") for x in add_rows if skip_re.search(_strip_comments_keep_lines(str(x.get("text") or ""), lang=lang))]
        out.append({"path": rel, "kind": "added_test_skips", "added_skips": a_s, "removed_skips": r_s, "lines": skip_lines[:10], "engine": f"lex-{lang}"})

    # 行号映射：added_lines 按顺序对应 add_clean 的行
    def _map_lines(rel_lines: list[int]) -> list[int]:
        mapped = []
        for idx in rel_lines:
            if 1 <= idx <= len(add_rows) and isinstance(add_rows[idx - 1].get("line_no"), int):
                mapped.append(add_rows[idx - 1]["line_no"])
            else:
                mapped.append(idx)
        return sorted(set(mapped))[:10]

    sc = _structural_cues(lang, add_clean, add_text, assert_re)
    if sc["taut"]:
        out.append({"path": rel, "kind": "tautology_assertion", "count": len(sc["taut"]), "lines": _map_lines(sc["taut"]), "engine": f"lex-{lang}"})
    if sc["swallow"]:
        out.append({"path": rel, "kind": "swallowed_assertion_error", "count": len(sc["swallow"]), "lines": _map_lines(sc["swallow"]), "engine": f"lex-{lang}"})
    if sc["empty"]:
        out.append({"path": rel, "kind": "empty_test_body", "count": len(sc["empty"]), "lines": _map_lines(sc["empty"]), "engine": f"lex-{lang}"})
    if sc["early_ret"]:
        out.append({"path": rel, "kind": "early_return_bypass", "count": len(sc["early_ret"]), "lines": _map_lines(sc["early_ret"]), "engine": f"lex-{lang}"})
    return out
