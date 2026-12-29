#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""selfgap 扫描：只读本仓库 audits/<slug>/ 档案，确定性提取「本系统自身可能存在的缺口」线索。

严格边界：
- 只读本仓库档案目录，**完全不访问被审项目目录**（零写入、零读取目标）；
- 只产线索（cues），不是结论、不自动记为缺口、不改评分/门禁/规则；
- 每条线索必须由审计员反证后，才用 `auditkit selfgap note` 记录成候选。
"""

from __future__ import annotations

import json
from pathlib import Path

from .core import AuditError, audit_dir, load_json, now_iso, slug_ok_or_raise, write_json

SCAN_SCHEMA = "selfgap-scan/v1"


def _to_int(v) -> int:
    """档案计数字段兼容非数字字符串（如旧档案里的 "unknown"），不抛未捕获 ValueError。"""
    try:
        return int(v or 0)
    except (TypeError, ValueError):
        return 0


def _read(adir: Path, name: str, not_checked: list[str]):
    p = adir / name
    if not p.is_file():
        not_checked.append(name)
        return None
    try:
        doc = load_json(p)
    except AuditError:
        not_checked.append(f"{name}（解析失败）")
        return None
    return doc if isinstance(doc, dict) else None


def scan_self_gaps(home: Path, slug: str) -> dict:
    """从一次审计档案中确定性提取自身缺口线索；不写目标项目、不改任何规则。"""
    slug = slug_ok_or_raise(slug)
    adir = audit_dir(home, slug)
    if not adir.is_dir():
        raise AuditError(f"审计档案不存在: audits/{slug}（请先对该 slug 运行 scan/precheck 或完整审计）")

    cues: list[dict] = []
    not_checked: list[str] = []

    def rel(name: str) -> str:
        return f"audits/{slug}/{name}"

    def add(kind: str, severity: str, title: str, symptom: str, impact: str, evidence: list[str]):
        cues.append({
            "cue_id": f"CUE-{len(cues) + 1:03d}", "kind_suggested": kind, "severity": severity,
            "title": title, "symptom": symptom, "impact": impact, "evidence": evidence,
        })

    scores = _read(adir, "scores.json", not_checked)
    if scores is not None:
        comp = scores.get("completeness") or {}
        reasons = [str(x) for x in (comp.get("reasons") or [])]
        if comp.get("status") == "incomplete" and reasons:
            add("process_gap", "high", "本轮审计未达 complete，自身规则或流程可能存在缺口",
                "completeness=incomplete：" + "；".join(reasons[:6]),
                "审计结论被降级为不完整；须确认是规则过严/过松、工具缺能力，还是被审项目确实无法取证",
                [rel("scores.json")])
        unver = scores.get("unverified") or {}
        n_items = len(unver.get("dimension_items") or [])
        n_crit = len(unver.get("output_criteria") or [])
        if n_items or n_crit:
            add("tool_gap", "high", "存在未检查项，本系统可能缺少取证手段或规则未覆盖",
                f"未检查工程项 {n_items} 个、未检查产出准则 {n_crit} 个",
                "未检查项不计分但会拉低覆盖率；反复出现说明工具/规则对该类项目缺能力",
                [rel("scores.json")])
        sp = scores.get("single_pass") or {}
        sp_reasons = [str(x) for x in (sp.get("reasons") or [])]
        if sp.get("passed") is False and sp_reasons:
            add("rule_gap", "high", "一次审完硬门槛未通过，门槛设计或证据口径可能不适配",
                "；".join(sp_reasons[:6]),
                "一次审完失败会让完整度判 incomplete；须确认门槛是否过严或证据反稀释口径是否需修正",
                [rel("scores.json")])
        eq = scores.get("evidence_quality") or {}
        if _to_int(eq.get("diluted_item_count") or 0) > 0:
            add("process_gap", "medium", "证据稀释：L3+ 项仅由被过度共用的证据支撑",
                f"diluted_item_count={eq.get('diluted_item_count')}",
                "说明本轮取证粒度不足；须确认是取证流程问题还是该项本身无法取得项级证据",
                [rel("scores.json")])

    dc = _read(adir, "deepchecks.json", not_checked)
    if dc is None and (adir / "scoring.json").is_file():
        add("process_gap", "high", "已有评分骨架但缺少 deepchecks.json",
            "audits/<slug>/scoring.json 存在而 deepchecks.json 缺失",
            "缺少 deepchecks 会让 score 判 incomplete；须确认是流程漏跑还是命令在目标上失败",
            [rel("scoring.json")])
    if dc is not None:
        fc = ((dc.get("modules") or {}).get("function_complexity") or {})
        non_py = _to_int(fc.get("non_python_code_files_not_covered") or 0)
        if non_py > 0:
            add("tool_gap", "medium", "函数级复杂度线索只覆盖 Python，非 Python 代码未覆盖",
                f"non_python_code_files_not_covered={non_py}",
                "非 Python 项目的函数级臃肿无法用确定性工具取证，只能靠人工阅读；属本系统已知能力边界",
                [rel("deepchecks.json")])
        unread = _to_int(fc.get("unreadable_or_oversize_count") or 0)
        if unread > 0:
            add("tool_gap", "medium", "存在超限或不可读源码文件，工具未解析",
                f"unreadable_or_oversize_count={unread}",
                "超限/不可读文件的内容级线索缺失；须确认是否需要更细的分块读取策略",
                [rel("deepchecks.json")])
        syn = _to_int(fc.get("syntax_error_count") or 0)
        if syn > 0:
            add("tool_gap", "medium", "存在语法错误文件，AST 解析失败",
                f"syntax_error_count={syn}",
                "解析失败的文件不会产生函数级线索；须确认是否需要容错解析或先修目标",
                [rel("deepchecks.json")])
        doc_cmds = dc.get("documented_commands") or []
        if doc_cmds:
            add("process_gap", "low", "文档声明的验真/自检命令未由工具自动执行（需用户明确同意）",
                f"documented_commands={len(doc_cmds)} 条，工具默认只提取不实跑",
                "未实跑时 doc-claims-executed 只能降级；这是刻意的安全边界，不是缺陷，但须在报告如实披露",
                [rel("deepchecks.json")])

    ac = _read(adir, "agentchecks.json", not_checked)
    if ac is not None:
        ac_nc = [str(x) for x in (ac.get("not_checked") or [])]
        if ac_nc:
            add("tool_gap", "medium", "编码 Agent 护栏专项存在未检查项",
                "；".join(ac_nc[:6]),
                "专项线索不计入 A/B/C，但未检查项会让结论边界不清；须确认是否需要补探测能力",
                [rel("agentchecks.json")])

    scan = _read(adir, "scan.json", not_checked)
    if scan is not None:
        skipped = _to_int(scan.get("skipped_generated_files") or 0)
        if skipped > 0:
            add("tool_gap", "low", "生成物/归档/快照目录被跳过内容级扫描（已知盲区）",
                f"skipped_generated_files={skipped}",
                "跳过目录内的密钥/JSON/行数不做检查；属性能与安全权衡，须在报告如实披露而非当作已检查",
                [rel("scan.json")])

    ledger_p = adir / "ledger.jsonl"
    if ledger_p.is_file():
        unknown = 0
        total = 0
        for line in ledger_p.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(rec, dict):
                continue
            total += 1
            acc = rec.get("process_cost_accuracy") or rec.get("input_token_accuracy")
            if str(acc or "").lower() == "unknown":
                unknown += 1
        if total and unknown:
            add("process_gap", "low", "资源账本精度存在 unknown，成本无法完全复算",
                f"ledger 条目 {total} 条，其中精度 unknown {unknown} 条",
                "成本/Token 结论只能标 estimated/unknown；须确认是否需要更细的计量手段",
                [rel("ledger.jsonl")])
    else:
        not_checked.append("ledger.jsonl")

    payload = {
        "schema": SCAN_SCHEMA, "slug": slug, "scanned_at": now_iso(),
        "cue_count": len(cues), "cues": cues, "not_checked": not_checked,
        "advisory_only": True, "affects_scores": False, "affects_gate": False, "gate_effect": "none",
        "note": ("线索不是结论：每条必须由审计员反证（确认是本系统自身缺口，而非被审项目的问题）后，"
                 "才用 auditkit selfgap note 记录为候选；未反证的线索不得写成缺口，也不得据此改规则。"),
        "next": "auditkit selfgap note --entry <entry.json>（证据须为本仓库内真实存在的相对定位）",
    }
    write_json(adir / "selfgap-cues.json", payload)
    return payload
