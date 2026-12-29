#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自身缺口（selfgap）基础层：规范化、确定性核验、落盘与生命周期常量。

定位：记录「本系统在审计/改造别的项目（含被 Skill/CLI/MCP 跨工作区调用）时暴露的自身能力缺口」。
**只产候选与受控任务，绝不自动修改本仓库代码、规则、门禁或 rubric**；落地必须走 IMPLEMENT 授权 + 沙盒 + 非作者独立复核。

与 intake 的区别：intake 只收「有外部可核查出处」的知识条目；selfgap 收的是本系统自己的缺口，
证据必须是本仓库内真实存在的相对定位（禁止编造定位、禁止写入被审项目绝对路径与任何密钥）。
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime
from pathlib import Path

from .core import (
    AuditError, _canonical_hash, find_secret_matches, load_json, now_iso, redact_text,
    safe_join, slug_ok_or_raise, write_json,
)
from .scoring_base import _five_questions_valid

SELFGAP_SCHEMA = "selfgap/v1"
SELFGAP_KINDS = ("tool_gap", "rule_gap", "false_negative", "false_positive", "process_gap", "doc_gap")
SELFGAP_STATUSES = ("candidate", "accepted", "rejected", "promoted", "resolved")
# 仍占用查重名额的状态：rejected 允许修正后重新记录
ACTIVE_DUP_STATUSES = {"candidate", "accepted", "promoted", "resolved"}
# gate_impact 只允许 none / tighten：自我进化不得放宽自身门禁（loosen 一律拒绝）
GATE_IMPACTS = ("none", "tighten")
ENTRY_SURFACES = ("skill", "cli", "mcp", "bridge", "audit", "self")

_FIELD_KEYS = ("kind", "title", "symptom", "impact", "evidence", "proposal", "gate_impact",
               "five_questions", "context")
_CONTEXT_KEYS = ("slug", "entry", "command")
_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
# 被审项目私有信息护栏：记录里不得出现绝对路径 / 用户目录 / file:// （防止把被审项目路径写进本仓库）
# 盘符模式要求前面不是字母数字，避免把 https:// 里的 "s:/" 误判成盘符
_ABS_PATH_RE = re.compile(
    r"(?<![A-Za-z0-9])[A-Za-z]:[\\/]"  # Windows 盘符 C:\ 或 C:/
    r"|(?<![A-Za-z0-9])[A-Za-z]\s*：\s*[\\/]"  # 全角冒号 C：\ 或 C：/
    r"|\\\\[^\s\\/]+\\[^\s\\/]*"  # UNC \\server\share
    r"|(?<![A-Za-z0-9_])/(?:Users|home|etc|tmp|var|opt|usr|root|private|mnt|media|srv|Volumes)(?:/|$)"
    r"|(?<![A-Za-z0-9_])~/[A-Za-z0-9_.-]+"  # 用户目录 ~/xxx
    r"|file://",
    re.IGNORECASE,
)
_WEAKEN_HINTS = ("放宽", "降低", "跳过", "删掉", "删除", "不再要求", "免除", "弱化", "取消", "disable", "skip")
_WEAKEN_TARGETS = ("门禁", "校验", "复核", "测试", "证据", "阈值", "评分", "权重", "validate", "score", "review", "gate")


def selfgap_dir(home: Path) -> Path:
    return home / "learning" / "selfgaps"


def selfgap_id_or_raise(value: str) -> str:
    s = str(value or "").strip()
    if not _ID_RE.match(s) or ".." in s:
        raise AuditError(f"非法 selfgap id: {value!r}（仅限字母数字与 . _ -，1-64 字符，不含 ..）")
    return s


def selfgap_path(home: Path, gap_id: str) -> Path:
    return selfgap_dir(home) / f"{selfgap_id_or_raise(gap_id)}.json"


def load_record(home: Path, gap_id: str) -> dict:
    p = selfgap_path(home, gap_id)
    if not p.is_file():
        raise AuditError(f"自身缺口记录不存在: {gap_id}")
    doc = load_json(p)
    if not isinstance(doc, dict) or doc.get("schema") != SELFGAP_SCHEMA:
        raise AuditError(f"非法自身缺口记录文件: {p}")
    return doc


def save_record(home: Path, record: dict) -> Path:
    p = selfgap_path(home, record["id"])
    write_json(p, record)
    return p


def list_records(home: Path) -> list[dict]:
    d = selfgap_dir(home)
    if not d.is_dir():
        return []
    out = []
    for p in sorted(d.glob("*.json")):
        if not p.is_file() or p.name.endswith(".task.json"):
            continue
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(doc, dict) and doc.get("schema") == SELFGAP_SCHEMA:
            out.append(doc)
    out.sort(key=lambda r: (str(r.get("created_at") or ""), str(r.get("id") or "")))
    return out


def new_selfgap_id(home: Path, requested: str | None = None) -> str:
    if requested:
        gid = selfgap_id_or_raise(requested)
        if selfgap_path(home, gid).exists():
            raise AuditError(f"selfgap id 已存在: {gid}")
        return gid
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    for _ in range(20):
        gid = f"SG-{stamp}-{uuid.uuid4().hex[:4]}"
        if not selfgap_path(home, gid).exists():
            return gid
    raise AuditError("无法生成唯一 selfgap id")


def gap_hash(fields: dict) -> str:
    """缺口内容规范化哈希（防调包：核验/复核/落地各阶段必须对同一内容）。"""
    return _canonical_hash({k: (fields or {}).get(k) for k in _FIELD_KEYS})


def touch(record: dict, event: str, detail: str = "") -> None:
    ts = now_iso()
    record["updated_at"] = ts
    record.setdefault("history", []).append({"at": ts, "event": event, "detail": detail})


def contains_secret(text: str) -> bool:
    """统一密钥判定：覆盖 redact_text 与 find_secret_matches 两套规则。"""
    if not text:
        return False
    _, n_red = redact_text(text)
    return bool(n_red or find_secret_matches(text, "selfgap"))


def redact_for_output(text: str) -> str:
    """对外输出（stdout/stderr 错误信息）前的强制脱敏，防止路径或错误串夹带密钥原文。"""
    return redact_text(str(text))[0]


def has_private_abs_path(text: str) -> bool:
    return bool(_ABS_PATH_RE.search(text or ""))


def iter_strings(obj) -> list[str]:
    """递归收集结构体里的原始字符串值（不对 json.dumps 转义文本扫路径，避免反斜杠转义误判 UNC）。"""
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, dict):
        out: list[str] = []
        for v in obj.values():
            out.extend(iter_strings(v))
        return out
    if isinstance(obj, (list, tuple)):
        out = []
        for v in obj:
            out.extend(iter_strings(v))
        return out
    return []


def payload_has_abs_path(obj) -> bool:
    return any(has_private_abs_path(s) for s in iter_strings(obj))


def _append_jsonl_selfgap(path: Path, records: list[dict]) -> None:
    """以真追加方式写入 JSONL（不重写既有内容），加跨进程锁防并发丢行。"""
    from .bridge_common import interprocess_lock

    path.parent.mkdir(parents=True, exist_ok=True)
    body = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records)
    with interprocess_lock(path.parent / f"{path.name}.lock"):
        need_nl = False
        if path.exists() and path.stat().st_size > 0:
            with open(path, "rb") as rf:
                rf.seek(max(0, path.stat().st_size - 1))
                need_nl = rf.read(1) != b"\n"
        with open(path, "a", encoding="utf-8", newline="") as wf:
            if need_nl:
                wf.write("\n")
            wf.write(body)


def reject_record(record: dict, stage: str, reasons: list[str], extra: dict | None = None) -> None:
    record["status"] = "rejected"
    rec = {"stage": stage, "reasons": [str(x) for x in reasons], "at": now_iso()}
    if extra:
        rec.update(extra)
    record["reject"] = rec
    touch(record, f"rejected:{stage}", "; ".join(str(x) for x in reasons)[:300])


def normalize_entry(doc: dict) -> tuple[dict, list[str]]:
    """把用户 entry 规范成受控字段集合；结构错误只收集不抛异常，由 verify_gap 统一判失败。"""
    errors: list[str] = []
    fields = {k: doc.get(k) for k in _FIELD_KEYS if k in doc}
    for req in ("kind", "title", "symptom", "impact", "proposal"):
        v = fields.get(req)
        if not isinstance(v, str) or not v.strip():
            errors.append(f"缺少非空字符串字段: {req}")
    ev = fields.get("evidence")
    if isinstance(ev, str) and ev.strip():
        ev = [ev]
        fields["evidence"] = ev
    if not isinstance(ev, list) or not ev or not all(isinstance(x, str) and x.strip() for x in ev):
        errors.append("evidence 必须是非空字符串数组（每项为本仓库内真实存在的相对定位，可带 :行号 / :字段）")
    if fields.get("gate_impact") in (None, ""):
        fields["gate_impact"] = "none"
    ctx = fields.get("context")
    if ctx is None:
        ctx = {}
    if not isinstance(ctx, dict):
        errors.append("context 必须是对象（可含 slug / entry / command）")
        ctx = {}
    else:
        ctx = {k: v for k, v in ctx.items() if k in _CONTEXT_KEYS}
    if ctx.get("slug") is not None:
        try:
            ctx["slug"] = slug_ok_or_raise(str(ctx["slug"]))
        except AuditError as exc:
            errors.append(f"context.slug 非法: {exc}")
    if ctx.get("entry") is not None and str(ctx["entry"]) not in ENTRY_SURFACES:
        errors.append("context.entry 只能是: " + " / ".join(ENTRY_SURFACES))
    fields["context"] = ctx
    return fields, errors


def verify_gap(home: Path, fields: dict, exclude_id: str | None = None) -> dict:
    """确定性核验：结构、证据真实存在、门禁方向、查重、密钥与被审项目私有信息护栏。"""
    errors: list[str] = []
    warnings: list[str] = []

    kind = fields.get("kind")
    if kind not in SELFGAP_KINDS:
        errors.append("kind 必须是: " + " / ".join(SELFGAP_KINDS))
    for req in ("title", "symptom", "impact", "proposal"):
        if not isinstance(fields.get(req), str) or not fields[req].strip():
            errors.append(f"缺少非空字符串字段: {req}")

    ev = fields.get("evidence")
    if not isinstance(ev, list) or not ev:
        errors.append("evidence 必须是非空数组（不得编造定位）")
    else:
        for i, item in enumerate(ev, 1):
            if not isinstance(item, str) or not item.strip():
                errors.append(f"evidence[{i}] 必须是非空字符串")
                continue
            path_part = item.split(":", 1)[0].strip()
            try:
                p = safe_join(home, path_part, "evidence 路径")
            except AuditError as exc:
                errors.append(f"evidence[{i}] 非法（只接受本仓库内相对路径）: {exc}")
                continue
            if not p.is_file():
                errors.append(f"evidence[{i}] 指向的文件不存在（不得编造定位）: {redact_for_output(path_part)}")

    gi = fields.get("gate_impact")
    if gi not in GATE_IMPACTS:
        errors.append(
            "gate_impact 只能是 none / tighten；**禁止 loosen**（自我进化不得放宽自身门禁、证据要求或独立复核；"
            "确需调整规则须由用户明确授权后走 intake/rubric 变更流程）"
        )

    if not _five_questions_valid(fields.get("five_questions")):
        errors.append(
            "必须提供完整五问记录 five_questions（problem / usage / impact_if_removed / simpler_alternative / cost "
            "或 5 条非空回答）：自我进化最容易变成自我膨胀，先证明是真缺口、有更简单替代与成本，再谈改造"
        )

    title = str(fields.get("title") or "").strip().lower()
    if title:
        for rec in list_records(home):
            if rec.get("id") == exclude_id or rec.get("status") not in ACTIVE_DUP_STATUSES:
                continue
            other = str((rec.get("fields") or {}).get("title") or "").strip().lower()
            if other and other == title:
                errors.append(f"与既有自身缺口记录重复（相同标题）: {rec.get('id')}")

    strings = iter_strings(fields)
    joined = "\n".join(strings)
    if payload_has_abs_path(fields):
        errors.append("记录含绝对路径 / 用户目录 / file:// （可能泄露被审项目私有信息），请改为本仓库相对定位")
    _, n_red = redact_text(joined)
    secret_detected = any(contains_secret(s) for s in strings)
    if secret_detected:
        errors.append("记录疑似包含密钥/令牌等敏感凭据，拒绝写入（原文不落盘）")

    text = " ".join(str(fields.get(k) or "") for k in ("title", "symptom", "proposal"))
    low = text.lower()
    if any(h in low for h in _WEAKEN_HINTS) and any(t in low for t in _WEAKEN_TARGETS):
        warnings.append(
            "措辞疑似放宽门禁/降低要求：独立复核人须重点核对；确认属放宽的不得由 selfgap 落地，"
            "须由用户明确授权后走规则变更流程"
        )

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "checked_at": now_iso(),
        "gap_hash": gap_hash(fields),
        "secret_detected": secret_detected,
        "redactions": n_red,
    }
