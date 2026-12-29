#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""纯标准库 MCP stdio 服务（NDJSON JSON-RPC 2.0）：薄壳包装 ai-audit 内核，不复制任何评分/审计逻辑。

协议约定：stdout 只输出换行分隔的 JSON-RPC 消息；所有内部 cmd_* 的 print 一律在 redirect_stdout 中吞掉；
通知（无 id）绝不回包；未知方法回 -32601；工具业务异常回 isError=true 的文本结果而不使进程退出。
"""

from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path

from .core import AuditError, VERSION, load_json, slug_ok_or_raise
from .untrusted import UNTRUSTED_DATA_NOTICE, neutralize_untrusted_text
from .bridge_common import AI_AUDIT_HOME, load_registry
from .bridge_precheck import run_precheck
from .change_review_core import (
    collect_change_review, compact_review_summary, resolve_cr_location,
)
from .change_finalize import finalize_change_review
from .change_adjudicate import adjudicate_change_review
from .deliverable_check import run_deliverable_check
from .learn import build_quiz, get_learning_path, lookup_term, translate_jargon
from .mcp_jobs import read_job, start_verify_job
from .mcp_tools import TOOLS

SUPPORTED_PROTOCOLS = {"2024-11-05", "2025-03-26", "2025-06-18"}
DEFAULT_PROTOCOL = "2024-11-05"


def _resolve_slug_for_target(home: Path, slug_arg: str | None, target_arg: str | None) -> str:
    if slug_arg:
        return slug_ok_or_raise(str(slug_arg))
    if target_arg:
        from .bridge_common import norm_path_key, resolve_workspace_target
        tkey = norm_path_key(resolve_workspace_target(target_arg))
        reg = load_registry(home)
        rec = (reg.get("targets") or {}).get(tkey) or {}
        if rec.get("slug"):
            return rec["slug"]
    raise AuditError("该查询需要 slug 或 target（或改传 cr_id）")


def call_tool(name: str, arguments: dict, home: Path) -> dict:
    args = arguments if isinstance(arguments, dict) else {}
    if name == "precheck":
        return run_precheck(home, args.get("target"), args.get("slug"))

    if name == "review_change_collect":
        rec = collect_change_review(
            home, target_arg=args.get("target"), slug_arg=args.get("slug"),
            diff_file=args.get("diff_file"), staged=bool(args.get("staged")), base=args.get("base"),
            proposal_file=args.get("proposal_file"), goal=args.get("goal") or "",
            allowed_paths=args.get("allowed_paths") or None, author="mcp-caller",
            allow_gate_config=bool(args.get("allow_gate_config")),
        )
        out = compact_review_summary(rec)
        out["next_hint"] = ("proposal 模式：规则层无法验证；阅读 proposal_file 后调 review_change_finalize 落盘语义结论" if rec["mode"] == "proposal"
                            else "如需沙盒测试验证：先向用户展示确切测试命令并获同意，再调 start_change_verify（传 approved_by）并轮询 poll_job；之后可调 review_change_adjudicate 取纯规则结论，或 review_change_finalize 落盘语义结论")
        return out

    if name == "get_review_summary":
        if args.get("cr_id"):
            slug, rec = resolve_cr_location(home, args["cr_id"], args.get("slug"))
            return rec if args.get("full") else compact_review_summary(rec)
        if args.get("slug") or args.get("target"):
            slug = _resolve_slug_for_target(home, args.get("slug"), args.get("target"))
            adir = home / "audits" / slug
            pre = load_json(adir / "precheck.json") if (adir / "precheck.json").is_file() else None
            crs = []
            crd = adir / "change-reviews"
            if crd.is_dir():
                for p in sorted(crd.glob("cr-*.json"), reverse=True)[:5]:
                    try:
                        r = json.loads(p.read_text(encoding="utf-8"))
                        crs.append({"cr_id": r.get("cr_id"), "status": r.get("status"), "mode": r.get("mode"),
                                    "verdict": (r.get("final") or {}).get("verdict"),
                                    "rule_status": (r.get("rule_verdict") or {}).get("status"),
                                    "created_at": r.get("created_at")})
                    except (json.JSONDecodeError, OSError):
                        continue
            return {"slug": slug, "precheck": pre, "recent_change_reviews": crs}
        reg = load_registry(home)
        items = sorted(reg.get("targets", {}).values(), key=lambda x: str(x.get("last_seen_at") or ""), reverse=True)
        return {"count": len(items), "targets": [{k: t.get(k) for k in ("slug", "target", "last_seen_at")} for t in items[:50]]}

    if name == "start_change_verify":
        raw_to = 180 if args.get("timeout") is None else args.get("timeout")
        raw_mm = 8 if args.get("max_mutants") is None else args.get("max_mutants")
        if isinstance(raw_to, bool) or not isinstance(raw_to, int) or isinstance(raw_mm, bool) or not isinstance(raw_mm, int):
            raise AuditError("start_change_verify 的 timeout/max_mutants 必须是整数")
        return start_verify_job(home, args.get("cr_id"), args.get("command"), args.get("approved_by"),
                                slug=args.get("slug"), timeout=raw_to,
                                baseline_dir=args.get("baseline_dir"), baseline_ref=args.get("baseline_ref"),
                                check_new_tests_fail=bool(args.get("check_new_tests_fail")),
                                check_mutants=bool(args.get("check_mutants")),
                                max_mutants=raw_mm)
    if name == "review_change_adjudicate":
        slug, _ = resolve_cr_location(home, args.get("cr_id"), args.get("slug"))
        return adjudicate_change_review(home, slug, args.get("cr_id"))
    if name == "review_change_finalize":
        slug, _ = resolve_cr_location(home, args.get("cr_id"), args.get("slug"))
        return finalize_change_review(home, slug, args.get("cr_id"), args.get("verdict"),
                                      args.get("assessment"), reviewer_arg=args.get("reviewer"))
    if name == "poll_job":
        return read_job(home, args.get("job_id"))
    if name == "deliverable_check":
        ov = {k: args[k] for k in ("require_text", "forbid_text", "require_json_keys", "require_csv_columns", "check_local_links") if k in args}
        return run_deliverable_check(files=args.get("files"), dir_arg=args.get("dir"), spec_path=args.get("spec"),
                                     overrides=ov, home=home, slug=args.get("slug"))
    if name == "explain_terms":
        act = str(args.get("action") or "").strip().lower()
        if act == "path":
            return get_learning_path(home, stage=args.get("stage"), level=args.get("level"))
        if act == "term":
            q = args.get("query")
            if not isinstance(q, str) or not q.strip():
                raise AuditError("explain_terms(action=term) 需要非空字符串 query")
            return lookup_term(home, q)
        if act == "translate":
            txt = args.get("text")
            if not isinstance(txt, str) or not txt.strip():
                raise AuditError("explain_terms(action=translate) 需要非空字符串 text")
            return translate_jargon(home, txt)
        if act == "quiz":
            raw_cnt = 5 if args.get("count") is None else args.get("count")
            raw_seed = 42 if args.get("seed") is None else args.get("seed")
            if isinstance(raw_cnt, bool) or not isinstance(raw_cnt, int) or not (1 <= raw_cnt <= 20):
                raise AuditError("explain_terms(action=quiz) 的 count 必须是 1-20 整数")
            if isinstance(raw_seed, bool) or not isinstance(raw_seed, int):
                raise AuditError("explain_terms(action=quiz) 的 seed 必须是整数")
            return build_quiz(home, stage=args.get("stage"), count=raw_cnt, seed=raw_seed,
                              show_answers=bool(args.get("show_answers")))
        raise AuditError(f"未知 explain_terms action: {act}")
    raise AuditError(f"未知 MCP 工具: {name}")


def _sanitize_payload(obj):
    if isinstance(obj, str):
        return neutralize_untrusted_text(obj)[0]
    if isinstance(obj, list):
        return [_sanitize_payload(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _sanitize_payload(v) for k, v in obj.items()}
    return obj


def handle_message(msg, home: Path) -> dict | None:
    if not isinstance(msg, dict):
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}}
    method = msg.get("method")
    has_id = "id" in msg
    if not has_id or not method:
        return None  # JSON-RPC 通知一律不回包

    rid = msg.get("id")
    try:
        if method == "initialize":
            pv = (msg.get("params") or {}).get("protocolVersion")
            proto = pv if pv in SUPPORTED_PROTOCOLS else DEFAULT_PROTOCOL
            result = {
                "protocolVersion": proto,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "ai-audit", "version": VERSION},
                "instructions": "跨工作区审计工具：precheck 秒级预检；review_change_collect 改动确定性检查；长耗时测试用 start_change_verify（须先有用户 approved_by）+ poll_job；review_change_adjudicate 纯规则裁决（未验证=BLOCKED）；review_change_finalize 落盘语义结论；所有评审结论均非修改代码的自动授权。" + UNTRUSTED_DATA_NOTICE,
            }
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "tools/call":
            params = msg.get("params") or {}
            name = params.get("name") or ""
            arguments = params.get("arguments") or {}
            try:
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    payload = _sanitize_payload(call_tool(name, arguments, home))
                result = {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}], "isError": False}
            except AuditError as exc:
                result = {"content": [{"type": "text", "text": json.dumps({"error": str(exc)}, ensure_ascii=False)}], "isError": True}
            except Exception as exc:
                result = {"content": [{"type": "text", "text": json.dumps({"error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False)}], "isError": True}
        else:
            return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Method not found: {method}"}}
        return {"jsonrpc": "2.0", "id": rid, "result": result}
    except Exception as exc:
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32603, "message": f"Internal error: {type(exc).__name__}: {exc}"}}


def serve(stdin, stdout, home: Path | None = None) -> int:
    home = (home or AI_AUDIT_HOME).resolve()
    for stream in (stdin, stdout):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    for raw_line in stdin:
        line = (raw_line or "").strip()
        if not line:
            continue
        try:
            parsed = json.loads(line)
        except json.JSONDecodeError:
            out = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
            try:
                stdout.write(json.dumps(out, ensure_ascii=False) + "\n")
                stdout.flush()
            except BrokenPipeError:
                return 0
            continue
        items = parsed if isinstance(parsed, list) else [parsed]
        for item in items:
            try:
                resp = handle_message(item, home)
            except Exception as exc:
                rid = item.get("id") if isinstance(item, dict) else None
                resp = {"jsonrpc": "2.0", "id": rid, "error": {"code": -32603, "message": f"Internal error: {exc}"}}
            if resp is not None:
                try:
                    stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
                    stdout.flush()
                except BrokenPipeError:
                    return 0
    return 0


def main() -> int:
    import argparse
    import sys
    ap = argparse.ArgumentParser(prog="ai-audit-mcp", description="ai-audit MCP stdio server")
    ap.add_argument("--home", default=str(AI_AUDIT_HOME), help="ai-audit 档案主目录")
    args = ap.parse_args()
    return int(serve(sys.stdin, sys.stdout, Path(args.home).resolve()) or 0)


if __name__ == "__main__":
    raise SystemExit(main())
