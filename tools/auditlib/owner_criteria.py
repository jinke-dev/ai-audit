#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""主人友好型轻量验收准则解析：支持 --must "..." 与纯文本/Markdown --checklist 清单。"""

from __future__ import annotations

import re
from pathlib import Path

from .core import AuditError

_LIST_PREFIX_RE = re.compile(r"^\s*(?:[-*+]\s+(?:\[[ xX]\]\s+)?|\d+[.、)]\s+)")
_WEIGHT_SUFFIX_RE = re.compile(r"\s*[（(]\s*(?:权重|weight)\s*[:：=]?\s*(\d+(?:\.\d+)?)\s*[）)]\s*$", re.I)


def add_owner_acceptance_args(parser) -> None:
    parser.add_argument("--must", action="append", default=None, help="用人话写主人必须满足的产出标准（可重复），自动转为 explicit 验收准则")
    parser.add_argument("--checklist", help="纯文本/Markdown 验收清单文件（支持 `- [ ] 条目` 或每行一条），自动转为 explicit 验收准则")
    parser.add_argument("--only-custom", action="store_true", help="只用主人提供的 --must/--checklist/--criteria 准则，不混入模板推断准则")


def _parse_item_text(raw: str) -> tuple[str, float]:
    s = _LIST_PREFIX_RE.sub("", str(raw or "").strip()).strip()
    if not s:
        return "", 10.0
    weight = 10.0
    m = _WEIGHT_SUFFIX_RE.search(s)
    if m:
        val = float(m.group(1))
        if val <= 0:
            raise AuditError(f"主人验收准则权重必须为正数: {raw!r}")
        weight = val
        s = s[: m.start()].strip()
    return s, weight


def _next_owner_id(used_ids: set[str], counter: int) -> tuple[str, int]:
    while f"owner_{counter}" in used_ids:
        counter += 1
    cid = f"owner_{counter}"
    used_ids.add(cid)
    return cid, counter + 1


def load_owner_criteria(must_items: list[str] | None, checklist_path: str | None,
                        existing_ids: set[str] | None = None) -> list[dict]:
    used = set(existing_ids or ())
    out: list[dict] = []
    idx = 1

    for raw in must_items or []:
        name, weight = _parse_item_text(raw)
        if not name:
            continue
        cid, idx = _next_owner_id(used, idx)
        out.append({"id": cid, "name": name, "weight": weight, "source": "owner_cli", "basis": "explicit"})

    if checklist_path:
        p = Path(checklist_path).expanduser().resolve()
        if not p.is_file():
            raise AuditError(f"--checklist 文件不存在: {p}")
        added_from_file = 0
        in_fence = False
        for line in p.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            stripped = line.strip()
            if stripped.startswith("```") or stripped.startswith("~~~"):
                in_fence = not in_fence
                continue
            if (in_fence or not stripped or stripped.startswith("#") or stripped.startswith(">")
                    or stripped.startswith("<!--") or set(stripped) <= {"-", "*", "_", "|", ":", " "}):
                continue
            name, weight = _parse_item_text(stripped)
            if not name:
                continue
            cid, idx = _next_owner_id(used, idx)
            out.append({"id": cid, "name": name, "weight": weight, "source": f"owner_checklist:{p.name}", "basis": "explicit"})
            added_from_file += 1
        if added_from_file == 0:
            raise AuditError(f"--checklist 文件中未解析到有效验收条目: {p}")

    return out
