#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""失败可见性 / fail-open 线索扫描（2026-12-28 新增）.

背景：被审项目测试全绿、文档称已工程化，但真实跑批里关键步骤（取图、证据收集、外部调用）
失败被 broad except 吞掉、按"加分项/fail-open"降级，产出缺件仍能通过闸门。这类问题
结构扫描/单测覆盖看不出来，必须靠运行证据与失败路径审计。

本模块只给确定性线索（不计分、不改 complete 门槛）：审计员须在 rel-validation /
rel-output-check / obs-error / test-delivery-gap 里逐条反证或列为发现。
"""

from __future__ import annotations

import re
from pathlib import Path

_EXCEPT_RE = re.compile(r"\bexcept\b[^:]*:")
_SWALLOW_HEAD_RE = re.compile(
    r"^(pass|continue|return\s*(?:\[\]|\{\}|None|''|\"\"))\s*(?:#.*)?$"
)
_EMPTY_ASSIGN_RE = re.compile(
    r"^[A-Za-z_][\w.\[\]'\"]*\s*=\s*(?:\[\]|\{\}|None|''|\"\")\s*(?:#.*)?$"
)
_OPTIONAL_RE = re.compile(
    r"不挡出稿|永不挡|图是加分项|加分项.*不挡|不阻断.*出稿|不挡写|fail[-_ ]?open|失败.*跳过|跳过.*不挡"
)


def _is_swallow(first: str) -> bool:
    return bool(_SWALLOW_HEAD_RE.match(first) or _EMPTY_ASSIGN_RE.match(first))


def _top_by_file(rows: list[dict], limit: int = 20) -> list[dict]:
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["path"]] = counts.get(row["path"], 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return [{"path": p, "count": c} for p, c in ranked[:limit]]


def failopen_payload(target: Path, code_rels: list[str], read_text_fn) -> dict:
    """扫描非测试源码里的 broad-except 静默吞错与 fail-open 降级线索."""
    scanned = 0
    swallows: list[dict] = []
    optional: list[dict] = []
    for rel in code_rels:
        if not str(rel).endswith(".py"):
            continue
        scanned += 1
        try:
            text = read_text_fn(Path(target) / rel, limit=600_000)
        except Exception:  # noqa: BLE001
            continue
        lines = text.splitlines()
        for i, line in enumerate(lines):
            m = _EXCEPT_RE.search(line)
            if not m:
                continue
            inline = line[m.end() :].split("#", 1)[0].strip()
            if inline:
                if _is_swallow(inline):
                    swallows.append(
                        {"path": rel, "line": i + 1, "code": line.strip()[:140]}
                    )
                continue
            indent = len(line) - len(line.lstrip())
            parts: list[str] = []
            for j in range(i + 1, min(len(lines), i + 10)):
                nxt = lines[j]
                if not nxt.strip():
                    continue
                if len(nxt) - len(nxt.lstrip()) <= indent:
                    break
                parts.append(nxt.strip())
                if len(parts) >= 2:
                    break
            if parts:
                first = parts[0].split("#", 1)[0].strip()
                if _is_swallow(first):
                    swallows.append(
                        {"path": rel, "line": i + 1, "code": line.strip()[:140]}
                    )
        for i, line in enumerate(lines):
            if _OPTIONAL_RE.search(line):
                optional.append(
                    {"path": rel, "line": i + 1, "code": line.strip()[:140]}
                )
    return {
        "scanned_files": scanned,
        "swallow_except_count": len(swallows),
        "swallow_samples": swallows[:40],
        "optional_cue_count": len(optional),
        "optional_cue_samples": optional[:30],
        "swallow_by_file": _top_by_file(swallows),
        "optional_by_file": _top_by_file(optional),
        "note": "启发式线索，不计分、不改 complete 门槛；审计员须在 rel-validation / rel-output-check / obs-error / test-delivery-gap 中反证或列为发现：关键产出链路的失败不能静默降级成空产出。",
    }
