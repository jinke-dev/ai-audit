#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MCP 工具 Schema 定义（由 mcp_server.py 拆分以保持模块精简）。"""

from __future__ import annotations

TOOLS = [
    {
        "name": "precheck",
        "description": "对指定项目做秒级确定性预检（扫描、flags、模块规模/上帝文件/超400行、循环依赖、JSON 合法性、密钥模式、交付索引）。不写目标项目目录，审计产物写入 ai-audit 自身 audits/<slug>/。0 模型 Token。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "target": {"type": "string", "description": "被审项目绝对路径（强烈建议显式传入，不传则用服务端 cwd）"},
                "slug": {"type": "string", "description": "可选档案标识；不传按目录名+路径哈希自动生成"},
            },
            "additionalProperties": False,
        },
        "annotations": {"title": "项目秒级确定性预检", "readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "review_change_collect",
        "description": "采集并确定性检查一个改动（不传来源参数时默认抓目标 git 工作区未提交改动与未跟踪新文件）：路径穿越、allowed_paths 越界、新增行密钥、依赖变更、测试缺口、受影响测试，给出 hard_blockers。纯静态不执行测试。语义判定随后由调用方 AI 结合代码上下文完成。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "target": {"type": "string", "description": "目标项目绝对路径（不传用服务端 cwd，建议显式传）"},
                "slug": {"type": "string"},
                "diff_file": {"type": "string", "description": "unified diff / .patch 文件路径（四选一）"},
                "staged": {"type": "boolean", "description": "仅审已 git add 的暂存区改动"},
                "base": {"type": "string", "description": "与某 git 引用比较（git diff <base>）"},
                "proposal_file": {"type": "string", "description": "未写代码的方案说明文件路径（四选一）"},
                "goal": {"type": "string", "description": "声明的本次改动目的（用于合理性对齐）"},
                "allowed_paths": {"type": "array", "items": {"type": "string"}, "description": "声明允许修改的路径前缀或通配模式"},
                "allow_gate_config": {"type": "boolean", "description": "是否显式允许本次改动修改 CI/linter/测试闸门配置（默认 false 硬阻断）"},
            },
            "additionalProperties": False,
        },
        "annotations": {"title": "改动确定性检查采集", "readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False},
    },
    {
        "name": "get_review_summary",
        "description": "只读查询已有结果：传 cr_id 返回该次改动评审（含 verify 与 final 判定）；传 slug/target 返回 precheck 摘要与最近改动评审列表；都不传时列出已登记的目标项目。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "cr_id": {"type": "string"},
                "slug": {"type": "string"},
                "target": {"type": "string"},
                "full": {"type": "boolean", "description": "true 时返回 cr_id 完整 JSON（默认精简摘要）"},
            },
            "additionalProperties": False,
        },
        "annotations": {"title": "查询审计与改动评审摘要", "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "review_change_adjudicate",
        "description": "纯规则裁决一个已 collect（diff 模式还应先完成 start_change_verify）的改动评审：不接受调用方 verdict，由脚本按硬门禁 + 沙盒回归给出 PASS/FAIL/BLOCKED（写盘 rec.rule_verdict 并返回）。未跑沙盒测试或套件本身未全绿一律 BLOCKED，不默认放行。",
        "inputSchema": {
            "type": "object",
            "properties": {"cr_id": {"type": "string"}, "slug": {"type": "string"}},
            "required": ["cr_id"],
            "additionalProperties": False,
        },
        "annotations": {"title": "改动评审纯规则裁决", "readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False},
    },
    {
        "name": "review_change_finalize",
        "description": "落盘语义裁判结论（finalize）：调用方阅读代码后提交 verdict 与 assessment；工具仍强制拦截硬门禁未决、P0/P1 发现与 approve 冲突等。用户拒绝硬门禁时不得用本工具绕过。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "cr_id": {"type": "string"},
                "slug": {"type": "string"},
                "verdict": {"type": "string", "enum": ["approve", "revise", "reject", "insufficient_evidence"]},
                "assessment": {
                    "type": "object",
                    "description": "裁判意见：{reviewer?, notes(必填), findings:[{title,priority,detail,file,evidence,...}], recommendation?, simpler_alternative?, test_changes_justification?}",
                    "required": ["notes"],
                    "properties": {
                        "reviewer": {"type": "string"}, "notes": {"type": "string"},
                        "findings": {"type": "array", "items": {"type": "object"}},
                        "recommendation": {"type": "string"}, "simpler_alternative": {"type": "string"},
                        "minimal_change_opinion": {"type": "string"},
                        "test_changes_justification": {"type": "string"},
                        "gate_changes_justification": {"type": "string"},
                        "allow_self_approve": {"type": "boolean"},
                    },
                },
                "reviewer": {"type": "string", "description": "裁判者标识（缺省取 assessment.reviewer）"},
            },
            "required": ["cr_id", "verdict", "assessment"],
            "additionalProperties": False,
        },
        "annotations": {"title": "改动评审语义定稿", "readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False},
    },
    {
        "name": "start_change_verify",
        "description": "异步启动沙盒回归测试（后台工作进程在系统临时目录 before/after 两份副本分别跑 command 并对比新增失败测试与新增上帝文件/循环依赖；立即返回 job_id 不阻塞会话，跑完自动删除副本、不碰目标项目）。强制要求 approved_by：调用前必须已获得用户对这条确切 command 的明确同意。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "cr_id": {"type": "string", "description": "review_change_collect 返回的 cr_id"},
                "command": {"type": "string", "description": "要执行的测试/验证命令（按参数拆分不经 shell）"},
                "approved_by": {"type": "string", "description": "明确同意这条确切命令的用户/角色标识（非空，必填）"},
                "slug": {"type": "string"},
                "timeout": {"type": "integer", "minimum": 5, "maximum": 1200, "default": 180},
                "baseline_dir": {"type": "string", "description": "可选：显式指定改动前基线目录（非 git 项目推荐）"},
                "baseline_ref": {"type": "string", "description": "可选：git 项目基线 ref/commit（默认 HEAD 或 --base）"},
                "check_new_tests_fail": {"type": "boolean", "description": "可选：TDD 红灯校验（将测试改动单独打到旧基线上运行，确认新测试会失败）"},
                "check_mutants": {"type": "boolean", "description": "可选：diff 级 Python AST 轻量变异测试"},
                "max_mutants": {"type": "integer", "minimum": 1, "maximum": 20, "default": 8},
            },
            "required": ["cr_id", "command", "approved_by"],
            "additionalProperties": False,
        },
        "annotations": {"title": "后台启动改动沙盒回归", "readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False},
    },
    {
        "name": "poll_job",
        "description": "只读查询 start_change_verify 的后台任务状态：status 为 queued/running/done/completed_with_findings/failed。",
        "inputSchema": {
            "type": "object",
            "properties": {"job_id": {"type": "string"}},
            "required": ["job_id"],
            "additionalProperties": False,
        },
        "annotations": {"title": "查询后台任务进度", "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "deliverable_check",
        "description": "确定性交付物一键验货（0 模型 Token，只读）：拦截空文件、占位符（TODO/TBD/待补充等）、Markdown 空章节、损坏或空 JSON/CSV/HTML/PDF/Office 文档、缺失必备文本/键/列与疑似密钥泄漏（拒绝探测疑似凭据文件）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "files": {"type": "array", "items": {"type": "string"}},
                "dir": {"type": "string"},
                "spec": {"type": "string"},
                "require_text": {"type": "array", "items": {"type": "string"}},
                "forbid_text": {"type": "array", "items": {"type": "string"}},
                "require_json_keys": {"type": "array", "items": {"type": "string"}},
                "require_csv_columns": {"type": "array", "items": {"type": "string"}},
                "check_local_links": {"type": "boolean"},
                "slug": {"type": "string"},
            },
            "additionalProperties": False,
        },
        "annotations": {"title": "确定性交付物一键验货", "readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "explain_terms",
        "description": "零基础 AI 工程化大白话教学（0 Token，只读）：查学习路线（path）、精讲术语（term，含中文谐音/生活类比/反忽悠反问/一手出处）、翻译一段 AI 原话里的黑话（translate）或抽随堂测验（quiz）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["path", "term", "translate", "quiz"]},
                "query": {"type": "string", "description": "action=term 时必填（如 Git / 幻觉 / T020）"},
                "text": {"type": "string", "description": "action=translate 时必填（粘贴 AI 回复或报错）"},
                "stage": {"type": "integer", "minimum": 1, "maximum": 6},
                "level": {"type": "string", "enum": ["beginner", "intermediate", "advanced"]},
                "count": {"type": "integer", "minimum": 1, "maximum": 20},
                "seed": {"type": "integer"},
                "show_answers": {"type": "boolean"},
            },
            "required": ["action"],
            "additionalProperties": False,
        },
        "annotations": {"title": "零基础 AI 工程化大白话讲解与黑话翻译", "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
    },
]
