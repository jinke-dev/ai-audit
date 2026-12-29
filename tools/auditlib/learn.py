#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""零基础 AI 工程化大白话学习引擎（0 Token，离线可用）：学习路线、精讲卡、AI 黑话翻译机、自测题与速查手册。"""

from __future__ import annotations

import json
import random
import re
from pathlib import Path

from .core import AuditError, home_dir, now_iso, resolve_asset, slug_ok_or_raise
from .learn_fmt import (
    STAGE_TITLES, build_handbook_markdown, format_path_human, format_quiz_human,
    format_term_human, format_translate_human,
)
from .teaching import _jsonl_load, _teaching_stats, load_glossary  # noqa: F401

_ASCII_WORD_RE = re.compile(r"^[A-Za-z0-9_.+/\- ]+$")


def load_learning_glossary(home: Path) -> list[dict]:
    """优先读 home/learning/glossary.jsonl，独立 wheel 安装时自动回退随包只读词表。"""
    p = resolve_asset(home, "learning/glossary.jsonl")
    if not p.exists():
        return []
    out = []
    for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise AuditError(f"glossary.jsonl 第 {i} 行不是合法 JSON: {exc}")
    return out


def _learning_status_map(home: Path, terms: list[dict]) -> tuple[dict[str, str], dict[str, int]]:
    entries = _jsonl_load(home / "learning" / "learning-log.jsonl")
    tstats, _ = _teaching_stats(entries, terms)
    status: dict[str, str] = {}
    weak_cnt: dict[str, int] = {}
    for st in tstats:
        key = str(st.get("id") or st.get("term") or "").lower()
        wc = int(st.get("weak_count") or 0)
        weak_cnt[key] = wc
        status[key] = "weak" if wc > 0 else "learned"
    return status, weak_cnt


def _term_status(t: dict, status_map: dict[str, str]) -> str:
    return status_map.get(str(t.get("id") or "").lower()) or status_map.get(str(t.get("en") or "").lower()) or "unlearned"


def get_learning_path(home: Path, stage: int | None = None, level: str | None = None) -> dict:
    terms = load_learning_glossary(home)
    status_map, _ = _learning_status_map(home, terms)
    filtered = [
        t for t in terms
        if (stage is None or int(t.get("stage") or 0) == stage)
        and (level is None or str(t.get("level") or "").lower() == level)
    ]
    filtered.sort(key=lambda x: (int(x.get("stage") or 99), str(x.get("id") or "")))
    stages_out: list[dict] = []
    for st_num in sorted({int(t.get("stage") or 0) for t in filtered}):
        rows = []
        for t in filtered:
            if int(t.get("stage") or 0) != st_num:
                continue
            rows.append({
                "id": t.get("id"), "en": t.get("en"), "zh": t.get("zh"),
                "pronounce_cn": t.get("pronounce_cn", ""), "level": t.get("level", "beginner"),
                "status": _term_status(t, status_map), "plain": t.get("plain", ""),
            })
        stages_out.append({
            "stage": st_num, "title": STAGE_TITLES.get(st_num, f"第 {st_num} 阶段"),
            "total": len(rows), "learned": sum(1 for r in rows if r["status"] == "learned"),
            "terms": rows,
        })
    learned_all = sum(1 for t in filtered if _term_status(t, status_map) == "learned")
    weak_all = [t for t in filtered if _term_status(t, status_map) == "weak"]
    unlearned_all = [t for t in filtered if _term_status(t, status_map) == "unlearned"]
    rec_pool = weak_all + unlearned_all
    recommended = [{"id": t.get("id"), "en": t.get("en"), "zh": t.get("zh"), "stage": t.get("stage"), "status": _term_status(t, status_map)} for t in rec_pool[:3]]
    return {
        "total_terms": len(filtered), "learned_terms": learned_all, "weak_terms": len(weak_all),
        "progress_pct": round(learned_all * 100 / len(filtered), 1) if filtered else 0.0,
        "recommended_next": recommended, "stages": stages_out,
    }


def _match_terms(terms: list[dict], query: str) -> list[dict]:
    q = (query or "").strip().lower()
    if not q:
        return []
    exact = []
    partial = []
    for t in terms:
        tid = str(t.get("id") or "").strip().lower()
        en = str(t.get("en") or "").strip().lower()
        en_base = re.sub(r"\s*\([^)]*\)", "", en).strip()
        zh = str(t.get("zh") or "").strip().lower()
        aliases = [str(a).strip().lower() for a in (t.get("aliases") or []) if str(a).strip()]
        if q in {tid, en, en_base, zh} or q in aliases:
            exact.append(t)
        elif any(q in s for s in (en, zh, str(t.get("plain") or "").lower(), *aliases)):
            partial.append(t)
    return exact if exact else partial


def lookup_term(home: Path, query: str) -> dict:
    terms = load_learning_glossary(home)
    hits = _match_terms(terms, query)
    if not hits:
        raise AuditError(f"词表里没找到「{query}」。可先运行 auditkit learn path 查看全部 6 个阶段，或用 auditkit learn translate 直接贴整段话翻译。")
    if len(hits) == 1:
        return {"match_type": "exact", "term": hits[0], "candidates": []}
    return {
        "match_type": "multiple", "term": None,
        "candidates": [{"id": t.get("id"), "en": t.get("en"), "zh": t.get("zh"), "stage": t.get("stage")} for t in hits[:12]],
    }


def _mark_term_learned(home: Path, term: dict, slug: str | None = None) -> dict:
    from .bridge_common import interprocess_lock
    safe_slug = slug_ok_or_raise(slug) if slug else "self-study"
    log_path = home / "learning" / "learning-log.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with interprocess_lock(home / "learning" / ".learning-log.lock"):
        entry = {
            "logged_at": now_iso(), "slug": safe_slug,
            "terms": [{"term": term.get("en"), "id": term.get("id"), "zh": term.get("zh"), "depth": "deep", "note": "learn term"}],
            "weak_points": [],
        }
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
        entries = _jsonl_load(log_path)
        glossary = load_learning_glossary(home)
        tstats, wstats = _teaching_stats(entries, glossary)
        lines = [
            "# 术语教学日志", "",
            "> 本文件由 auditkit teaching / learn 自动重建；原始记录在 learning-log.jsonl。", "",
            "## 术语学习统计", "",
            "| 术语 | 中文 | 出现次数 | 深度解释 | 一句话 | 薄弱标记 | 建议深度 | 最近出现 |",
            "|---|---|---:|---:|---:|---:|---|---|",
        ]
        for st in tstats:
            lines.append(f"| {st.get('id') or '-'} {st.get('term') or ''} | {st.get('zh') or ''} | {st['encounters']} | {st['deep']} | {st['brief']} | {st['weak_count']} | {st['suggested_depth']} | {st.get('last_seen') or ''} |")
        lines += ["", "## 薄弱项", ""]
        lines += [f"- {w['text']}（出现 {w['count']} 次，最近 {w.get('last_seen') or ''}）" for w in wstats] or ["- （暂无）"]
        (home / "learning" / "learning-log.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"logged": True, "id": term.get("id"), "en": term.get("en"), "log": str(log_path)}


def _term_needles(t: dict) -> list[str]:
    raw: list[str] = []
    en = str(t.get("en") or "").strip()
    if en:
        raw.append(en)
        base = re.sub(r"\s*\([^)]*\)", "", en).strip()
        if base and base != en:
            raw.append(base)
        for part in re.findall(r"\(([^)]+)\)", en):
            p = part.strip()
            if len(p) >= 2:
                raw.append(p)
        if "/" in base:
            for seg in base.split("/"):
                s = seg.strip()
                if len(s) >= 2:
                    raw.append(s)
    zh = str(t.get("zh") or "").strip()
    if zh:
        zh_base = re.sub(r"（[^）]*）", "", zh).strip()
        if len(zh_base) >= 2:
            raw.append(zh_base)
    for al in t.get("aliases") or []:
        s = str(al).strip()
        if len(s) >= 2:
            raw.append(s)
    seen, out = set(), []
    for x in raw:
        k = x.lower()
        if k not in seen and k not in {"包", "代理", "工具", "框架", "接口", "监控", "提交", "缓存", "记忆", "温度", "回归", "分支", "仓库", "开源"}:
            seen.add(k)
            out.append(x)
    return out


_LOWER_OK_SHORT = {"git", "api", "cli", "env", "llm", "mcp", "tdd", "rag", "css", "sql", "csv"}


def _matches_needle(text: str, needle: str) -> bool:
    if _ASCII_WORD_RE.match(needle):
        short_strict = len(needle) <= 3 and needle.lower() not in _LOWER_OK_SHORT
        flags = 0 if short_strict else re.IGNORECASE
        # 英文复数/常用变形容忍（如 mock→mocks、regression test→regression tests），短缩写不加后缀
        suf = "" if short_strict else r"(?:s|es|ed|ing)?"
        if " " in needle:
            parts = needle.split()
            last = parts[-1]
            stem = last[:-3] if (len(last) > 6 and last.lower().endswith("ing")) else last
            last_pat = f"(?:{re.escape(last)}|{re.escape(stem)}{suf})" if stem != last else (re.escape(last) + suf)
            pat = r"(?<![A-Za-z0-9_])" + r"\s+".join([re.escape(w) for w in parts[:-1]] + [last_pat]) + r"(?![A-Za-z0-9_])"
        else:
            pat = r"(?<![A-Za-z0-9_])" + re.escape(needle) + suf + r"(?![A-Za-z0-9_])"
        return bool(re.search(pat, text, flags))
    return needle.lower() in text.lower()


def translate_jargon(home: Path, text: str) -> dict:
    terms = load_learning_glossary(home)
    matched: list[dict] = []
    for t in terms:
        hits = [n for n in _term_needles(t) if _matches_needle(text, n)]
        if hits:
            matched.append({
                "id": t.get("id"), "stage": int(t.get("stage") or 99),
                "en": t.get("en"), "zh": t.get("zh"), "ipa": t.get("ipa", ""),
                "pronounce_cn": t.get("pronounce_cn", ""), "plain": t.get("plain", ""),
                "analogy": t.get("analogy", ""), "anti_bs_question": t.get("anti_bs_question", ""),
                "matched_by": sorted(set(hits), key=len, reverse=True)[:3],
            })
    matched.sort(key=lambda x: (x["stage"], str(x["id"])))
    return {"input_chars": len(text), "matched_count": len(matched), "terms": matched}


def build_quiz(home: Path, stage: int | None = None, count: int = 5, seed: int = 42, show_answers: bool = False) -> dict:
    terms = [t for t in load_learning_glossary(home) if isinstance(t.get("quiz"), dict) and (stage is None or int(t.get("stage") or 0) == stage)]
    if not terms:
        raise AuditError("没有找到匹配条件的自测题")
    status_map, _ = _learning_status_map(home, terms)
    weak = [t for t in terms if _term_status(t, status_map) == "weak"]
    rest = [t for t in terms if _term_status(t, status_map) != "weak"]
    rng = random.Random(seed)
    rng.shuffle(weak)
    rng.shuffle(rest)
    picked = (weak + rest)[: max(1, count)]
    items = []
    for idx, t in enumerate(picked, 1):
        q = t["quiz"]
        row = {
            "no": idx, "id": t.get("id"), "stage": t.get("stage"),
            "term": f"{t.get('en')}（{t.get('zh')}）",
            "question": q.get("question", ""), "options": list(q.get("options") or []),
        }
        if show_answers:
            row["answer"] = q.get("answer", "")
            row["explain"] = q.get("explain", "")
        items.append(row)
    return {"stage": stage, "count": len(items), "seed": seed, "show_answers": show_answers, "questions": items}


def render_handbook_markdown(home: Path, stage: int | None = None) -> str:
    return build_handbook_markdown(load_learning_glossary(home), stage=stage)


def add_learn_parser(sub) -> None:
    lp = sub.add_parser("learn", help="零基础 AI 工程化大白话学习引擎（0 Token，离线可用）：路线/精讲/黑话翻译/自测/手册")
    lp.set_defaults(func=cmd_learn)
    ls = lp.add_subparsers(dest="learn_action", required=True)
    p = ls.add_parser("path", help="查看 6 阶段学习路线与进度")
    p.add_argument("--stage", type=int, choices=[1, 2, 3, 4, 5, 6])
    p.add_argument("--level", choices=["beginner", "intermediate", "advanced"])
    p.add_argument("--json", action="store_true")
    t = ls.add_parser("term", help="大白话精讲一个术语（含谐音/类比/反忽悠反问/出处）")
    t.add_argument("query", help="英文、中文、缩写或 ID（如 Git / 幻觉 / T020）")
    t.add_argument("--mark-learned", action="store_true", help="顺便记入学习日志 learning-log.jsonl")
    t.add_argument("--slug", help="与 --mark-learned 连用，记录来源项目标识")
    t.add_argument("--json", action="store_true")
    tr = ls.add_parser("translate", help="AI 黑话翻译机：把一段 AI 回复里的黑话逐词翻成人话")
    src = tr.add_mutually_exclusive_group(required=True)
    src.add_argument("--text")
    src.add_argument("--file")
    tr.add_argument("--json", action="store_true")
    qz = ls.add_parser("quiz", help="抽随堂自测题（优先考薄弱项）")
    qz.add_argument("--stage", type=int, choices=[1, 2, 3, 4, 5, 6])
    qz.add_argument("--count", type=int, default=5)
    qz.add_argument("--seed", type=int, default=42)
    qz.add_argument("--show-answers", action="store_true")
    qz.add_argument("--json", action="store_true")
    hb = ls.add_parser("handbook", help="一键生成《零基础 AI 工程化大白话速查手册》Markdown")
    hb.add_argument("--out", help="输出文件路径（缺省打印到 stdout）")
    hb.add_argument("--stage", type=int, choices=[1, 2, 3, 4, 5, 6])


def cmd_learn(args) -> int:
    home = home_dir(args)
    act = args.learn_action
    as_json = bool(getattr(args, "json", False))
    if act == "path":
        data = get_learning_path(home, stage=args.stage, level=args.level)
        print(json.dumps(data, ensure_ascii=False, indent=2) if as_json else format_path_human(data))
        return 0
    if act == "term":
        res = lookup_term(home, args.query)
        if res["match_type"] == "multiple":
            if as_json:
                print(json.dumps(res, ensure_ascii=False, indent=2))
            else:
                print(f"找到多个相关术语，请说得更具体一点：")
                for c in res["candidates"]:
                    print(f"  - {c['id']} {c['en']}（{c['zh']} · 第 {c['stage']} 阶段）")
            return 0
        logged = _mark_term_learned(home, res["term"], slug=args.slug) if args.mark_learned else None
        if as_json:
            print(json.dumps({**res, **({"marked_learned": logged} if logged else {})}, ensure_ascii=False, indent=2))
        else:
            print(format_term_human(res["term"]))
            if logged:
                print(f"\n[已记录到学习日志] {logged['log']}")
        return 0
    if act == "translate":
        if args.file:
            from .core import is_secret_like_name
            fp = Path(args.file).expanduser().resolve()
            if not fp.is_file():
                raise AuditError(f"文件不存在: {fp}")
            if is_secret_like_name(fp.name):
                raise AuditError(f"拒绝读取疑似密钥/凭据文件: {fp.name}")
            if fp.stat().st_size > 512_000:
                raise AuditError("translate --file 超过 500KB，请裁剪后再翻译")
            text = fp.read_text(encoding="utf-8", errors="replace")
        else:
            text = args.text or ""
        data = translate_jargon(home, text)
        print(json.dumps(data, ensure_ascii=False, indent=2) if as_json else format_translate_human(data))
        return 0
    if act == "quiz":
        data = build_quiz(home, stage=args.stage, count=args.count, seed=args.seed, show_answers=bool(args.show_answers))
        print(json.dumps(data, ensure_ascii=False, indent=2) if as_json else format_quiz_human(data))
        return 0
    if act == "handbook":
        md = render_handbook_markdown(home, stage=args.stage)
        if args.out:
            out_p = Path(args.out).expanduser().resolve()
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(md, encoding="utf-8")
            print(json.dumps({"out": str(out_p), "chars": len(md)}, ensure_ascii=False))
        else:
            print(md)
        return 0
    raise AuditError(f"未知 learn 动作: {act}")
