#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""确定性交付物一键验货（0 模型 Token，只读）：拦截空文件、占位符、空章节、损坏 JSON/CSV/HTML、缺失必备内容与密钥泄漏。"""

from __future__ import annotations

import csv
import io
import json
import os
import re
from pathlib import Path
from urllib.parse import unquote

from .core import (
    AuditError, IGNORE_DIRS, audit_dir, find_secret_matches, home_dir, is_secret_like_name, load_json,
    now_iso, slug_ok_or_raise, write_json,
)

_PLACEHOLDER_RE = re.compile(
    r"(?-i:\b(?:TODO|TBD|FIXME)\b)|"
    r"(?i:lorem\s+ipsum|\[insert\s+[^\]]*\]|<placeholder[^>]*>)|"
    r"待补充|待填写|占位符|"
    r"\{\{[^}\n]{1,64}\}\}"
)
_MD_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_MD_LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+[\"'][^\"']*[\"'])?\)")
_SCRIPT_STYLE_RE = re.compile(r"(?is)<(?:script|style)\b[^>]*>.*?</(?:script|style)>")
_HTML_TAG_RE = re.compile(r"(?s)<[^>]+>")
_DEFAULT_EXTS = {".md", ".json", ".html", ".htm", ".csv", ".tsv", ".txt"}


def _split_csv_arg(val) -> list[str]:
    if not val:
        return []
    if isinstance(val, list):
        return [str(x).strip() for x in val if str(x).strip()]
    return [x.strip() for x in str(val).split(",") if x.strip()]


def _collect_targets(files: list[str] | None, dir_arg: str | None, exts: set[str], limit: int) -> list[Path]:
    out: list[Path] = []
    seen: set[str] = set()
    for raw in files or []:
        p = Path(raw).expanduser().resolve()
        key = os.path.normcase(str(p))
        if key not in seen:
            seen.add(key)
            out.append(p)
    if dir_arg:
        root = Path(dir_arg).expanduser().resolve()
        if not root.is_dir():
            raise AuditError(f"--dir 不存在或不是目录: {root}")
        for dp, dnames, fnames in os.walk(root, followlinks=False):
            dnames[:] = [d for d in sorted(dnames) if d.lower() not in IGNORE_DIRS and not d.startswith(".")]
            for name in sorted(fnames):
                if name.startswith("."):
                    continue
                p = Path(dp) / name
                if p.is_symlink() or p.suffix.lower() not in exts:
                    continue
                key = os.path.normcase(str(p.resolve()))
                if key not in seen:
                    seen.add(key)
                    out.append(p.resolve())
                    if len(out) >= limit:
                        return out
    if not out:
        raise AuditError("未找到待验货文件；请提供 --files 或包含匹配后缀文件的 --dir")
    return out[:limit]


def _check_markdown(path: Path, text: str, no_empty_sections: bool, check_links: bool) -> list[dict]:
    issues: list[dict] = []
    lines = text.splitlines()
    in_fence = False
    fence_char = ""
    visible_lines: list[tuple[int, str]] = []
    for idx, line in enumerate(lines, 1):
        st = line.lstrip()
        if st.startswith("```") or st.startswith("~~~"):
            ch = st[0]
            if not in_fence:
                in_fence, fence_char = True, ch
            elif ch == fence_char:
                in_fence, fence_char = False, ""
            continue
        if not in_fence:
            visible_lines.append((idx, line))
    if no_empty_sections:
        headings: list[tuple[int, int, str]] = []
        for idx, line in visible_lines:
            m = _MD_HEADING_RE.match(line)
            if m:
                headings.append((idx, len(m.group(1)), m.group(2)))
        for hi, (ln, lvl, title) in enumerate(headings):
            end_ln = len(lines) + 1
            for n_ln, n_lvl, _ in headings[hi + 1 :]:
                if n_lvl <= lvl:
                    end_ln = n_ln
                    break
            body = [
                l for l in lines[ln : end_ln - 1]
                if l.strip()
                and not _MD_HEADING_RE.match(l)
                and not re.match(r"^\s*(?:---+|\*\*\*+|___+|<!--.*-->|```|~~~)\s*$", l)
            ]
            if not body:
                issues.append({"rule": "empty_section", "message": f"Markdown 章节为空: {title}", "line": ln})
    if check_links:
        for idx, line in visible_lines:
            for m in _MD_LINK_RE.finditer(line):
                href = m.group(1).strip()
                if not href or href.startswith(("#", "http://", "https://", "mailto:", "tel:", "data:", "file://")):
                    continue
                target_rel = unquote(href.split("#", 1)[0].split("?", 1)[0])
                if not target_rel:
                    continue
                target_p = (path.parent / target_rel).resolve()
                if not target_p.exists():
                    issues.append({"rule": "broken_local_link", "message": f"本地链接目标不存在: {href}", "line": idx})
    return issues


def _is_empty_json_value(val) -> bool:
    if isinstance(val, str):
        return not val.strip()
    return val is None or val == [] or val == {}


def _check_json(text: str, require_keys: list[str]) -> list[dict]:
    issues: list[dict] = []
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return [{"rule": "invalid_json", "message": f"JSON 解析失败: {exc.msg}", "line": exc.lineno}]
    if data in ({}, [], "", None):
        return [{"rule": "empty_json", "message": "JSON 内容为空", "line": 1}]
    if require_keys:
        if not isinstance(data, dict):
            return [{"rule": "missing_json_keys", "message": "要求检查顶层键，但 JSON 不是对象", "line": 1}]
        for key in require_keys:
            if key not in data:
                issues.append({"rule": "missing_json_key", "message": f"缺少必填 JSON 键: {key}", "line": 1})
            elif _is_empty_json_value(data[key]):
                issues.append({"rule": "empty_json_value", "message": f"必填 JSON 键值为空: {key}", "line": 1})
    return issues


def _check_csv(path: Path, text: str, require_cols: list[str]) -> list[dict]:
    delim = "\t" if path.suffix.lower() == ".tsv" else ","
    try:
        rows = list(csv.reader(io.StringIO(text), delimiter=delim, strict=True))
    except csv.Error as exc:
        return [{"rule": "invalid_csv", "message": f"CSV/TSV 解析失败: {exc}", "line": 1}]
    if not rows or not any(c.strip() for c in rows[0]):
        return [{"rule": "empty_csv", "message": "CSV/TSV 缺少表头", "line": 1}]
    header = [c.strip() for c in rows[0]]
    issues: list[dict] = []
    for col in require_cols:
        if col not in header:
            issues.append({"rule": "missing_csv_column", "message": f"缺少必填列: {col}", "line": 1})
    data_rows = [r for r in rows[1:] if any(c.strip() for c in r)]
    if not data_rows:
        issues.append({"rule": "csv_no_data_rows", "message": "CSV/TSV 只有表头、无数据行", "line": 1})
    else:
        for ridx, r in enumerate(data_rows, 2):
            if len(r) != len(header):
                issues.append({"rule": "csv_ragged_row", "message": f"CSV/TSV 第 {ridx} 行列数 ({len(r)}) 与表头 ({len(header)}) 不一致", "line": ridx})
                break
    return issues


_BINARY_DELIVERABLE_EXTS = {".pdf", ".docx", ".xlsx", ".pptx", ".png", ".jpg", ".jpeg"}


def _check_binary_format(path: Path, raw: bytes) -> list[dict]:
    import zipfile
    ext = path.suffix.lower()
    if ext == ".pdf":
        if not raw.startswith(b"%PDF-") or b"%%EOF" not in raw[-2048:]:
            return [{"rule": "corrupt_pdf", "message": "PDF 缺少 %PDF- 文件头或 %%EOF 结束标记", "line": 1}]
        return []
    if ext == ".png":
        if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
            return [{"rule": "corrupt_image", "message": "PNG 文件魔数非法", "line": 1}]
        return []
    if ext in {".jpg", ".jpeg"}:
        if not raw.startswith(b"\xff\xd8\xff"):
            return [{"rule": "corrupt_image", "message": "JPEG 文件魔数非法", "line": 1}]
        return []
    office_parts = {
        ".docx": ("word/document.xml", True),
        ".xlsx": ("xl/workbook.xml", False),
        ".pptx": ("ppt/presentation.xml", False),
    }
    if ext in office_parts:
        member, check_text = office_parts[ext]
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as zf:
                names = set(zf.namelist())
                if member not in names:
                    return [{"rule": "corrupt_office_doc", "message": f"{ext} 缺少关键结构 {member}", "line": 1}]
                if check_text:
                    with zf.open(member) as mf:
                        xml_txt = mf.read(5 * 1024 * 1024).decode("utf-8", errors="replace")
                    if not re.sub(r"<[^>]+>", " ", xml_txt).strip():
                        return [{"rule": "empty_office_doc", "message": f"{ext} 正文为空", "line": 1}]
        except (zipfile.BadZipFile, OSError, KeyError):
            return [{"rule": "corrupt_office_doc", "message": f"{ext} 不是合法的 Office Zip 文档", "line": 1}]
    return []


def _check_single_file(path: Path, cfg: dict) -> dict:
    if is_secret_like_name(path.name):
        return {"path": str(path), "size_bytes": 0, "passed": False,
                "issues": [{"rule": "secret_file_blocked", "message": "拒绝读取疑似凭据/密钥文件（防止交付验货变成密钥探测通道）", "line": 1}]}
    if not path.exists() or not path.is_file():
        return {"path": str(path), "size_bytes": 0, "passed": False, "issues": [{"rule": "missing_file", "message": "文件不存在或不可读", "line": 1}]}
    size = path.stat().st_size
    issues: list[dict] = []
    if size == 0:
        return {"path": str(path), "size_bytes": 0, "passed": False, "issues": [{"rule": "empty_file", "message": "文件为 0 字节", "line": 1}]}
    if size < cfg["min_bytes"]:
        issues.append({"rule": "file_too_small", "message": f"文件大小 {size}B 小于下限 {cfg['min_bytes']}B", "line": 1})
    cap = cfg["max_bytes"] if cfg["max_bytes"] is not None else 20 * 1024 * 1024
    if size > cap:
        issues.append({"rule": "file_too_large", "message": f"文件大小 {size}B 超过上限 {cap}B", "line": 1})
        return {"path": str(path), "size_bytes": size, "passed": False, "issues": issues}
    raw = path.read_bytes()
    ext = path.suffix.lower()
    if ext in _BINARY_DELIVERABLE_EXTS:
        issues.extend(_check_binary_format(path, raw))
        return {"path": str(path), "size_bytes": size, "passed": not issues, "issues": issues}
    text = raw.decode("utf-8-sig", errors="replace")
    if not text.strip():
        issues.append({"rule": "whitespace_only", "message": "文件仅包含空白字符", "line": 1})
        return {"path": str(path), "size_bytes": size, "passed": False, "issues": issues}

    if cfg["no_placeholders"]:
        for idx, line in enumerate(text.splitlines(), 1):
            m = _PLACEHOLDER_RE.search(line)
            if m:
                issues.append({"rule": "placeholder", "message": f"命中占位符/待办字样: {m.group(0)}", "line": idx})
    if ext == ".json":
        issues.extend(_check_json(text, cfg["require_json_keys"]))
    elif ext in {".csv", ".tsv"}:
        issues.extend(_check_csv(path, text, cfg["require_csv_columns"]))
    elif ext == ".md":
        issues.extend(_check_markdown(path, text, cfg["no_empty_sections"], cfg["check_local_links"]))
    elif ext in {".html", ".htm"}:
        visible = _HTML_TAG_RE.sub(" ", _SCRIPT_STYLE_RE.sub(" ", text)).strip()
        if not visible:
            issues.append({"rule": "empty_html", "message": "HTML 剥离标签/脚本后无可见内容", "line": 1})

    for needle in cfg["require_text"]:
        if needle not in text:
            issues.append({"rule": "missing_required_text", "message": f"缺少必需文本: {needle}", "line": 1})
    for needle in cfg["forbid_text"]:
        pos = text.find(needle)
        if pos != -1:
            ln = text.count("\n", 0, pos) + 1
            issues.append({"rule": "forbidden_text", "message": f"命中禁用文本: {needle}", "line": ln})
    for pat in cfg["require_regex"]:
        if not re.search(pat, text, re.M):
            issues.append({"rule": "missing_required_regex", "message": f"未匹配必需正则: {pat}", "line": 1})
    for pat in cfg["forbid_regex"]:
        m = re.search(pat, text, re.M)
        if m:
            ln = text.count("\n", 0, m.start()) + 1
            issues.append({"rule": "forbidden_regex", "message": f"命中禁用正则: {pat}", "line": ln})
    if cfg["no_secrets"]:
        for h in find_secret_matches(text, path.name)[:10]:
            tail = str(h.get("locator") or "").rsplit(":", 1)[-1]
            ln = int(tail) if tail.isdigit() else 1
            issues.append({"rule": "secret_leak", "message": f"疑似密钥泄漏（{h['rule']}，已脱敏预览 {h['preview']}）", "line": ln})

    return {"path": str(path), "size_bytes": size, "passed": not issues, "issues": issues}


def run_deliverable_check(files: list[str] | None = None, dir_arg: str | None = None,
                          spec_path: str | None = None, overrides: dict | None = None,
                          ext_arg: str | None = None, limit: int = 50,
                          home: Path | None = None, slug: str | None = None) -> dict:
    spec = load_json(Path(spec_path).resolve()) if spec_path else {}
    if not isinstance(spec, dict):
        raise AuditError("--spec 必须是 JSON 对象")
    ov = overrides or {}
    raw_min = ov.get("min_bytes") if ov.get("min_bytes") is not None else spec.get("min_bytes", 1)
    raw_max = ov.get("max_bytes") if ov.get("max_bytes") is not None else spec.get("max_bytes")
    try:
        min_bytes = int(raw_min)
        max_bytes = None if raw_max is None else min(int(raw_max), 100 * 1024 * 1024)
    except (TypeError, ValueError) as exc:
        raise AuditError(f"min_bytes/max_bytes 必须是整数: {exc}") from exc
    cfg = {
        "min_bytes": min_bytes,
        "max_bytes": max_bytes,
        "require_text": list(spec.get("require_text") or []) + list(ov.get("require_text") or []),
        "forbid_text": list(spec.get("forbid_text") or []) + list(ov.get("forbid_text") or []),
        "require_regex": list(spec.get("require_regex") or []) + list(ov.get("require_regex") or []),
        "forbid_regex": list(spec.get("forbid_regex") or []) + list(ov.get("forbid_regex") or []),
        "require_json_keys": _split_csv_arg(spec.get("require_json_keys")) + _split_csv_arg(ov.get("require_json_keys")),
        "require_csv_columns": _split_csv_arg(spec.get("require_csv_columns")) + _split_csv_arg(ov.get("require_csv_columns")),
        "no_empty_sections": bool(spec.get("no_empty_sections", True)) and not bool(ov.get("allow_empty_sections")),
        "no_placeholders": bool(spec.get("no_placeholders", True)) and not bool(ov.get("allow_placeholders")),
        "check_local_links": bool(spec.get("check_local_links", False)) or bool(ov.get("check_local_links")),
        "no_secrets": bool(spec.get("no_secrets", True)) and not bool(ov.get("allow_secrets")),
    }
    if cfg["min_bytes"] < 0:
        raise AuditError("--min-bytes 不能为负数")
    for pat in cfg["require_regex"] + cfg["forbid_regex"]:
        try:
            re.compile(pat)
        except re.error as exc:
            raise AuditError(f"非法正则表达式 {pat!r}: {exc}") from exc
    exts = {e.lower() if e.startswith(".") else "." + e.lower() for e in _split_csv_arg(ext_arg)} if ext_arg else _DEFAULT_EXTS
    targets = _collect_targets(files, dir_arg, exts, max(1, min(int(limit or 50), 500)))
    results = [_check_single_file(p, cfg) for p in targets]
    failed_files = sum(1 for r in results if not r["passed"])
    report = {
        "schema": "deliverable-check/v1", "checked_at": now_iso(),
        "passed": failed_files == 0, "files_checked": len(results),
        "passed_files": len(results) - failed_files, "failed_files": failed_files,
        "issue_count": sum(len(r["issues"]) for r in results), "files": results,
    }
    if slug and home is not None:
        out_p = audit_dir(home, slug_ok_or_raise(slug)) / "deliverable-check.json"
        write_json(out_p, report)
        report["saved_to"] = str(out_p)
    return report


def add_deliverable_check_parser(sub) -> None:
    dc = sub.add_parser("deliverable-check", help="确定性交付物一键验货（0 Token，只读）：抓空文件/占位符/空章节/损坏 JSON/CSV/HTML 与密钥")
    dc.add_argument("--files", nargs="+", help="显式指定待验货交付物文件")
    dc.add_argument("--dir", dest="dir_arg", help="扫描指定目录中的交付物文件")
    dc.add_argument("--ext", help="目录扫描扩展名（逗号分隔，如 .md,.json,.csv）")
    dc.add_argument("--limit", type=int, default=50)
    dc.add_argument("--spec", help="可选 JSON 规则文件")
    dc.add_argument("--min-bytes", type=int, default=None)
    dc.add_argument("--max-bytes", type=int, default=None)
    dc.add_argument("--require-text", action="append", default=[])
    dc.add_argument("--forbid-text", action="append", default=[])
    dc.add_argument("--require-regex", action="append", default=[])
    dc.add_argument("--forbid-regex", action="append", default=[])
    dc.add_argument("--require-json-keys")
    dc.add_argument("--require-csv-columns")
    dc.add_argument("--check-local-links", action="store_true")
    dc.add_argument("--allow-placeholders", action="store_true")
    dc.add_argument("--allow-empty-sections", action="store_true")
    dc.add_argument("--allow-secrets", action="store_true")
    dc.add_argument("--slug", help="可选：把验货结果归档到 audits/<slug>/deliverable-check.json")
    dc.add_argument("--human", action="store_true", help="输出中文人话摘要而非 JSON")
    dc.set_defaults(func=cmd_deliverable_check)


def cmd_deliverable_check(args) -> int:
    ov = {
        "min_bytes": args.min_bytes, "max_bytes": args.max_bytes,
        "require_text": args.require_text, "forbid_text": args.forbid_text,
        "require_regex": args.require_regex, "forbid_regex": args.forbid_regex,
        "require_json_keys": args.require_json_keys, "require_csv_columns": args.require_csv_columns,
        "check_local_links": args.check_local_links, "allow_placeholders": args.allow_placeholders,
        "allow_empty_sections": args.allow_empty_sections, "allow_secrets": args.allow_secrets,
    }
    report = run_deliverable_check(files=args.files, dir_arg=args.dir_arg, spec_path=args.spec, overrides=ov,
                                   ext_arg=args.ext, limit=args.limit, home=home_dir(args), slug=args.slug)
    if getattr(args, "human", False):
        from .human_fmt import format_deliverable_check_human
        print(format_deliverable_check_human(report))
    else:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["passed"] else 1
