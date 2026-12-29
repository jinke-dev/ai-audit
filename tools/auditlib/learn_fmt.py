#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""零基础 AI 工程化学习引擎的人话排版与离线速查手册渲染。"""

from __future__ import annotations

STAGE_TITLES = {
    1: "第 1 阶段｜先听懂软件和文件（零基础入门）",
    2: "第 2 阶段｜听懂 AI 模型怎么干活",
    3: "第 3 阶段｜听懂怎么让 AI 自动干活不失控",
    4: "第 4 阶段｜听懂怎么验真、防 AI 糊弄",
    5: "第 5 阶段｜听懂工程架构与稳定运行",
    6: "第 6 阶段｜听懂安全护栏与人类主权",
}
LEVEL_LABELS = {"beginner": "入门", "intermediate": "进阶", "advanced": "深入"}


def _status_badge(st: str) -> str:
    return {"learned": "[已学]", "weak": "[薄弱]", "unlearned": "[未学]"}.get(st, "[未学]")


def format_path_human(data: dict) -> str:
    lines = [
        f"零基础 AI 工程化学习路线（已学 {data['learned_terms']}/{data['total_terms']}，进度 {data['progress_pct']}%，薄弱 {data['weak_terms']} 词）",
        "",
    ]
    if data["recommended_next"]:
        recs = "；".join(f"{r['id']} {r['en']}（{r['zh']}）" for r in data["recommended_next"])
        lines += [f"今日推荐先学：{recs}", ""]
    for st in data["stages"]:
        lines.append(f"## {st['title']}（{st['learned']}/{st['total']}）")
        for t in st["terms"]:
            pron = f" · 读作“{t['pronounce_cn']}”" if t["pronounce_cn"] else ""
            lines.append(f"  {_status_badge(t['status'])} {t['id']} {t['en']} / {t['zh']}{pron}")
            lines.append(f"      人话：{t['plain']}")
        lines.append("")
    lines.append("用法：auditkit learn term <词名> 精讲 ｜ auditkit learn translate --text \"<AI原话>\" 黑话翻译 ｜ auditkit learn quiz 随堂测验")
    return "\n".join(lines).rstrip()


def format_term_human(t: dict) -> str:
    return "\n".join([
        f"【{t.get('id')}】{t.get('en')}  ——  {t.get('zh')}",
        f"阶段：{STAGE_TITLES.get(int(t.get('stage') or 0), '通用')}（{LEVEL_LABELS.get(str(t.get('level')), '入门')}）",
        f"怎么念：中文谐音“{t.get('pronounce_cn') or '无'}” ｜ 音标 {t.get('ipa') or ''}",
        "",
        f"一句话人话：{t.get('plain')}",
        f"生活类比：{t.get('analogy')}",
        f"AI 平时会怎么说：{t.get('when_ai_says')}",
        f"反忽悠灵魂反问：{t.get('anti_bs_question')}",
        "",
        f"解决什么问题：{t.get('purpose')}",
        f"典型场景：{'；'.join(t.get('scenarios') or [])}",
        f"进阶专业定义：{t.get('technical')}",
        f"关联词：{'、'.join(t.get('related') or []) or '无'}",
        f"一手出处：{'；'.join(t.get('sources') or [])}",
    ])


def format_translate_human(data: dict) -> str:
    if not data["terms"]:
        return "这段话里没有命中内置 AI 工程化黑话词表。如果仍有不懂的词，可用 auditkit learn term <词名> 查询。"
    lines = [f"从这段话里翻译出 {data['matched_count']} 个 AI 工程化黑话（按由浅入深排列）：", ""]
    for i, t in enumerate(data["terms"], 1):
        lines.append(f"{i}. {t['en']}（{t['zh']}，读作“{t['pronounce_cn']}” · 第 {t['stage']} 阶段）")
        lines.append(f"   人话：{t['plain']}")
        if t.get("analogy"):
            lines.append(f"   类比：{t['analogy']}")
        if t.get("anti_bs_question"):
            lines.append(f"   你可以反问 AI：{t['anti_bs_question']}")
        lines.append("")
    return "\n".join(lines).rstrip()


def format_quiz_human(data: dict) -> str:
    lines = [f"AI 工程化随堂自测（共 {data['count']} 题，随机种子 {data['seed']}）", ""]
    for q in data["questions"]:
        lines.append(f"{q['no']}. [{q['id']} {q['term']}] {q['question']}")
        for opt in q["options"]:
            lines.append(f"   {opt}")
        if data["show_answers"]:
            lines.append(f"   答案：{q['answer']} —— {q['explain']}")
        lines.append("")
    if not data["show_answers"]:
        lines.append("提示：加上 --show-answers 查看答案和人话解析。")
    return "\n".join(lines).rstrip()


def build_handbook_markdown(terms: list[dict], stage: int | None = None) -> str:
    rows = [t for t in terms if stage is None or int(t.get("stage") or 0) == stage]
    rows.sort(key=lambda x: (int(x.get("stage") or 99), str(x.get("id") or "")))
    lines = [
        "# 零基础 AI 工程化大白话速查手册", "",
        "> 由 `auditkit learn handbook` 自动生成 · 面向不懂英语、不懂编程、不懂工程化的普通人。",
        "> 每个术语都附：中文谐音、生活类比、AI 常见原话、反忽悠灵魂反问与一手权威出处（0 编造）。", "",
        "## 目录", "",
    ]
    by_stage: dict[int, list[dict]] = {}
    for t in rows:
        by_stage.setdefault(int(t.get("stage") or 0), []).append(t)
    for st_num in sorted(by_stage):
        lines.append(f"- {STAGE_TITLES.get(st_num, f'第 {st_num} 阶段')}（{len(by_stage[st_num])} 词）")
    lines += ["", "---", ""]
    for st_num in sorted(by_stage):
        lines += [f"## {STAGE_TITLES.get(st_num, f'第 {st_num} 阶段')}", ""]
        for t in by_stage[st_num]:
            lines += [
                f"### {t['id']} {t['en']}（{t['zh']}）", "",
                f"- **怎么念**：中文谐音“{t.get('pronounce_cn', '')}” ｜ 音标 `{t.get('ipa', '')}` ｜ 难度：{LEVEL_LABELS.get(str(t.get('level')), '入门')}",
                f"- **一句话人话**：{t.get('plain', '')}",
                f"- **生活类比**：{t.get('analogy', '')}",
                f"- **AI 平时会怎么说**：{t.get('when_ai_says', '')}",
                f"- **反忽悠灵魂反问**：{t.get('anti_bs_question', '')}",
                f"- **专业定义（进阶）**：{t.get('technical', '')}",
                f"- **一手出处**：{'；'.join(t.get('sources') or [])}", "",
            ]
    lines += [
        "---", "", "## 快速上手练习", "", "```bash",
        "auditkit learn path",
        "auditkit learn term 幻觉",
        'auditkit learn translate --text "我加了 mock 跑完回归测试，准备提 PR 过 CI"',
        "auditkit learn quiz --stage 4 --show-answers",
        "```", "",
    ]
    return "\n".join(lines)
