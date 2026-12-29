#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""人类可读 CLI 输出排版器（零第三方依赖、纯文本无 ANSI 破坏重定向）。"""

from __future__ import annotations


def format_precheck_human(summary: dict) -> str:
    mods = summary.get("modules") or {}
    chk = summary.get("checks") or {}
    cues = summary.get("cues") or []
    lines = [
        f"=== ai-audit 秒级体检：{summary.get('slug')} ===",
        f"目标项目：{summary.get('target')}",
        f"只读保护：{'通过（原项目一字节未改）' if summary.get('read_only_target_unchanged') else '异常（目标哈希变化！）'}",
        f"规模概览：共 {summary.get('files_total')} 文件 ｜ 代码 {mods.get('code_files')} 个 / {mods.get('total_lines')} 行 ｜ 最大文件 {mods.get('max_lines')} 行",
        f"结构健康：上帝文件(≥800行) {mods.get('god_count', 0)} 个 ｜ 超大模块(>400行) {mods.get('oversized_count', 0)} 个 ｜ 循环依赖示例 {summary.get('cycle_sample_count', 0)} 组",
        f"基础体检：测试文件 {(summary.get('tests') or {}).get('count', 0)} 个 ｜ 坏 JSON {chk.get('json_invalid_count', 0)} 个 ｜ 疑似密钥 {chk.get('secret_finding_count', 0)} 处",
    ]
    if cues:
        lines += ["", "需要留意的线索："] + [f"  - {c}" for c in cues[:10]]
    else:
        lines += ["", "未发现明显静态风险线索。"]
    lines += ["", "提示：以上仅为秒级静态体检（0 Token，不直接打 A/B/C/S 分）。不懂上面某个词？试试 auditkit learn translate --text \"...\""]
    return "\n".join(lines)


def format_deliverable_check_human(report: dict) -> str:
    status = "通过（全部合格）" if report.get("passed") else "未通过（发现问题）"
    lines = [
        f"=== 交付物一键验货：{status} ===",
        f"检查文件：{report.get('files_checked', 0)} 个 ｜ 合格 {report.get('passed_files', 0)} 个 ｜ 不合格 {report.get('failed_files', 0)} 个 ｜ 问题总数 {report.get('issue_count', 0)}",
    ]
    for f in report.get("files") or []:
        mark = "[通过]" if f.get("passed") else "[问题]"
        lines.append(f"  {mark} {f.get('path')} ({f.get('size_bytes', 0)}B)")
        for iss in (f.get("issues") or [])[:8]:
            lines.append(f"      第 {iss.get('line', 1)} 行 [{iss.get('rule')}] {iss.get('message')}")
    if report.get("saved_to"):
        lines.append(f"\n报告已归档：{report['saved_to']}")
    return "\n".join(lines)


def format_review_collect_human(out: dict) -> str:
    s = out.get("summary") or {}
    blockers = out.get("hard_blockers") or []
    hc = out.get("hard_checks_summary") or {}
    lines = [
        f"=== 改动防作弊体检：{out.get('cr_id')} ===",
        f"目标项目：{out.get('target')}（模式：{out.get('mode')}）",
        f"改动规模：{s.get('files_count', 0)} 个文件（+{s.get('lines_added', 0)} / -{s.get('lines_removed', 0)} 行）｜ 代码 {s.get('code_files_changed_count', 0)} 个，测试 {s.get('test_files_changed_count', 0)} 个",
        f"门禁命中：非法路径 {hc.get('path_violations', 0)} ｜ 越界 {hc.get('scope_violations', 0)} ｜ 疑似密钥 {hc.get('secret_leak_count', 0)} ｜ 测试削弱/作弊 {hc.get('test_tampering_count', 0)} ｜ 闸门/屏蔽篡改 {hc.get('gate_tampering_count', 0)}",
    ]
    if blockers:
        lines += ["", "采集阶段已拦截的硬阻断项："] + [f"  - {b}" for b in blockers]
    if hc.get("test_tampering_count") or hc.get("gate_tampering_count"):
        lines.append("\n提示：已检出测试削弱或闸门/屏蔽篡改线索，运行 adjudicate 或 finalize 时将被硬拦截。")
    next_cmd = (out.get("next") or {}).get("verify_run")
    if next_cmd:
        lines.append(f"\n下一步建议：{next_cmd}")
    return "\n".join(lines)


def format_review_adjudicate_human(summary: dict) -> str:
    status = summary.get("status", "UNKNOWN")
    label = {"PASS": "通过（PASS）", "FAIL": "拦截失败（FAIL）", "BLOCKED": "信息不足暂阻断（BLOCKED）"}.get(status, status)
    lines = [
        f"=== 纯规则裁决：{label}（退出码 {summary.get('exit_code')}） ===",
        f"评审单：{summary.get('cr_id')} ｜ 依据：{summary.get('basis')} ｜ 沙盒测试通过：{summary.get('verified_by_tests')}",
    ]
    reasons = summary.get("reasons") or []
    if reasons:
        lines += ["", "裁决理由："] + [f"  - {r}" for r in reasons]
    return "\n".join(lines)


def format_score_human(result: dict) -> str:
    sc = result.get("scores") or {}
    lines = [
        f"=== 审计评分汇总：{result.get('slug')} ===",
        f"A 工程成熟度：{sc.get('A', {}).get('value')} / 100（覆盖率 {sc.get('A', {}).get('coverage')}，可信度 {sc.get('A', {}).get('confidence')}）",
        f"B 产出符合度：{sc.get('B', {}).get('value')} / 100（覆盖率 {sc.get('B', {}).get('coverage')}，可信度 {sc.get('B', {}).get('confidence')}）",
        f"C 工程适配度：{sc.get('C', {}).get('value')} / 100",
        f"S 综合参考分：{sc.get('S', {}).get('value')} / 100（权重预设：{sc.get('S', {}).get('preset') or 'default'}，仅作参考，必须三分数并列看）",
    ]
    alerts = result.get("alerts") or []
    if alerts:
        lines += ["", "短板/警示："] + [f"  - {a}" for a in alerts[:8]]
    return "\n".join(lines)
