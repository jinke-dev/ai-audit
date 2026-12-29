#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""selfgap 子命令的 argparse 装配（独立成模块，避免 cli.py 超过 400 行）。"""

from __future__ import annotations

from .selfgap_cmd import cmd_selfgap


def add_selfgap_parser(sub) -> None:
    p = sub.add_parser(
        "selfgap",
        help="自身缺口闭环：扫描/记录本系统自身的能力与审计缺口，经非作者独立复核后生成受控任务单（绝不自动改代码/规则/门禁）",
    )
    ss = p.add_subparsers(dest="selfgap_action", required=True)

    sc = ss.add_parser("scan", help="只读扫描 audits/<slug>/ 档案，输出自身缺口线索（不是结论，须反证后才 note）")
    sc.add_argument("--slug", required=True, help="已存在审计档案的 slug（只读本仓库档案，不访问被审项目）")

    n = ss.add_parser("note", help="记录一条自身缺口候选并立即做确定性核验；不通过直接 rejected（退出 1）")
    n.add_argument("--entry", required=True,
                   help="缺口 JSON：{kind, title, symptom, impact, evidence:[本仓库相对定位], proposal, "
                        "gate_impact(none|tighten), five_questions, context?}")
    n.add_argument("--id", help="指定缺口 ID（默认自动生成 SG-时间戳-随机）")
    n.add_argument("--author", help="记录作者标识（复核时 reviewer 必须 != author）")
    n.add_argument("--slug", help="发现该缺口时的审计 slug（写入 context.slug）")
    n.add_argument("--surface", choices=["skill", "cli", "mcp", "bridge", "audit", "self"],
                   help="发现该缺口时的调用入口（写入 context.entry）")

    c = ss.add_parser("check", help="重新执行确定性核验（结构/证据存在/门禁方向/查重/密钥/私有路径）")
    c.add_argument("--id", required=True)

    r = ss.add_parser("review", help="记录独立复核：reviewer≠author 且不得同上下文自审；pass 才可 promote")
    r.add_argument("--id", required=True)
    r.add_argument("--entry", required=True,
                   help="复核 JSON：{reviewer, reviewer_context, scope:[], verdict, notes, evidence:[], independence_level, findings_found?}")

    pr = ss.add_parser("promote", help="把已复核通过的缺口转成受控任务单（只写任务单，不改任何代码/规则/门禁）")
    pr.add_argument("--id", required=True)

    rs = ss.add_parser("resolve", help="凭本仓库自身 diff 评审记录关单（approve + 独立复核 + 沙盒全绿，proposal 不可）")
    rs.add_argument("--id", required=True)
    rs.add_argument("--cr-id", required=True, help="针对本仓库自身的改动评审 cr_id")
    rs.add_argument("--slug", help="可选：显式指定该 cr_id 所在 slug")

    rj = ss.add_parser("reject", help="手动拒绝（需 --reason；“不需要改造、维持现状”是正式有效结论）")
    rj.add_argument("--id", required=True)
    rj.add_argument("--reason", required=True)
    rj.add_argument("--approved-by")

    ls = ss.add_parser("list", help="列出自身缺口记录")
    ls.add_argument("--status", help="按状态过滤：candidate / accepted / rejected / promoted / resolved")

    sh = ss.add_parser("show", help="查看缺口完整记录")
    sh.add_argument("--id", required=True)

    p.set_defaults(func=cmd_selfgap)
