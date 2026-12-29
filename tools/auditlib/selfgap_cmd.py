#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""auditkit selfgap 子命令分发：scan / note / check / list / show / review / promote / resolve / reject。

定位：让 ai-audit 在审计/改造别的项目（含被 Skill/CLI 跨工作区调用）时，能把**自身**的功能缺失与审计不足
落成可核验、可独立复核、可受控落地的候选；全流程不自动修改本仓库任何代码、规则或门禁。
"""

from __future__ import annotations

import json
from pathlib import Path

from .core import AuditError, home_dir, load_json, now_iso, slug_ok_or_raise
from .selfgap_base import (
    SELFGAP_SCHEMA, SELFGAP_STATUSES, contains_secret, gap_hash, has_private_abs_path,
    list_records, load_record, new_selfgap_id, normalize_entry, payload_has_abs_path,
    redact_for_output, reject_record, save_record, touch, verify_gap,
)
from .selfgap_scan import scan_self_gaps
from .selfgap_review import promote_selfgap, resolve_selfgap, review_selfgap


def _summary_row(r: dict) -> dict:
    fields = r.get("fields") or {}
    revs = r.get("reviews") or []
    return {
        "id": r.get("id"), "status": r.get("status"), "author": r.get("author"),
        "kind": fields.get("kind"), "title": fields.get("title"),
        "gate_impact": fields.get("gate_impact"), "context": fields.get("context"),
        "created_at": r.get("created_at"), "updated_at": r.get("updated_at"),
        "checks_passed": (r.get("checks") or {}).get("passed"),
        "last_review_verdict": revs[-1].get("verdict") if revs else None,
        "last_review_independence": revs[-1].get("independence_level") if revs else None,
    }


def _cmd_note(home: Path, args) -> int:
    doc = load_json(Path(args.entry).resolve())
    if not isinstance(doc, dict):
        raise AuditError("--entry 必须是 JSON 对象（kind/title/symptom/impact/evidence/proposal/gate_impact/five_questions/context）")
    if args.slug or args.surface:
        ctx = dict(doc.get("context") or {}) if isinstance(doc.get("context"), dict) else {}
        if args.slug:
            ctx["slug"] = slug_ok_or_raise(args.slug)  # 显式 CLI 参数优先于 entry 内 context.slug
        if args.surface:
            ctx["entry"] = args.surface
        doc = {**doc, "context": ctx}

    author_raw = str(args.author if args.author is not None else doc.get("author") or "audit-agent")
    if contains_secret(author_raw):
        raise AuditError("author 疑似包含密钥/令牌等敏感凭据，已拒绝且原文不落盘")
    if has_private_abs_path(author_raw):
        raise AuditError("author 不得包含绝对路径 / 用户目录 / file://（防泄露本机路径），请用普通标识符")
    author = author_raw.strip() or "audit-agent"

    fields, norm_errors = normalize_entry(doc)
    gid = new_selfgap_id(home, args.id)

    chk = verify_gap(home, fields, exclude_id=gid)
    if norm_errors:
        chk["errors"] = norm_errors + chk["errors"]
        chk["passed"] = False
    # 双保险：所有对外输出的错误/警告先脱敏，绝不回显完整密钥
    chk["errors"] = [redact_for_output(e) for e in chk["errors"]]
    chk["warnings"] = [redact_for_output(w) for w in chk["warnings"]]

    if chk.get("secret_detected") or payload_has_abs_path(fields):
        # 疑似含密钥或私有绝对路径：原文一律不落盘，只在 stdout 给脱敏后的原因（exit 1）
        reason_next = ("记录疑似含密钥/凭据，已拒绝且未写入任何文件；请移除敏感内容后重新 note"
                       if chk.get("secret_detected") else
                       "记录含私有绝对路径/用户目录/file://，已拒绝且未写入任何文件；请改用相对定位后重新 note")
        print(json.dumps({
            "id": gid, "status": "rejected", "persisted": False, "checks_passed": False,
            "errors": chk["errors"], "warnings": chk["warnings"], "next": reason_next,
        }, ensure_ascii=False, indent=2))
        return 1

    rec = {
        "schema": SELFGAP_SCHEMA, "id": gid, "status": "candidate",
        "created_at": now_iso(), "updated_at": now_iso(),
        "author": author, "fields": fields, "checks": chk,
        "reviews": [], "task": None, "resolution": None, "history": [],
    }
    touch(rec, "noted", f"author={author}, kind={fields.get('kind')}")
    if not chk["passed"]:
        reject_record(rec, "check", chk["errors"])
    save_record(home, rec)
    print(json.dumps({
        "id": gid, "status": rec["status"], "persisted": True, "author": author,
        "kind": fields.get("kind"), "gate_impact": fields.get("gate_impact"),
        "checks_passed": chk["passed"], "errors": chk["errors"], "warnings": chk["warnings"],
        "gap_hash": chk["gap_hash"],
        "file": str(Path(home) / "learning" / "selfgaps" / f"{gid}.json"),
        "next": ("确定性核验通过，状态为 candidate；下一步由非作者独立复核人执行 auditkit selfgap review"
                 if rec["status"] == "candidate"
                 else "确定性核验未通过，已直接置为 rejected（不进入复核/落地）"),
    }, ensure_ascii=False, indent=2))
    return 0 if rec["status"] == "candidate" else 1


def _cmd_check(home: Path, args) -> int:
    rec = load_record(home, args.id)
    if rec.get("status") != "candidate":
        raise AuditError(f"仅 status=candidate 可重新 check（当前 {rec.get('status')}）")
    chk = verify_gap(home, rec.get("fields") or {}, exclude_id=rec["id"])
    chk["errors"] = [redact_for_output(e) for e in chk["errors"]]
    chk["warnings"] = [redact_for_output(w) for w in chk["warnings"]]
    prev_h = (rec.get("checks") or {}).get("gap_hash")
    rec["checks"] = chk
    if not chk["passed"]:
        reject_record(rec, "check", chk["errors"])
    else:
        touch(rec, "check_passed", "重新核验通过" if prev_h == chk["gap_hash"] else "外部状态变化（如证据文件补齐/查重对象变化），已重新核验通过")
    save_record(home, rec)
    print(json.dumps({"id": rec["id"], "status": rec["status"], "checks_passed": chk["passed"],
                      "gap_hash": chk["gap_hash"], "errors": chk["errors"], "warnings": chk["warnings"]},
                     ensure_ascii=False, indent=2))
    return 0 if chk["passed"] else 1


def cmd_selfgap(args) -> int:
    home = home_dir(args)
    act = args.selfgap_action
    if act == "scan":
        payload = scan_self_gaps(home, args.slug)
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0
    if act == "note":
        return _cmd_note(home, args)
    if act == "check":
        return _cmd_check(home, args)
    if act == "review":
        entry = load_json(Path(args.entry).resolve())
        return review_selfgap(home, args.id, entry)
    if act == "promote":
        return promote_selfgap(home, args.id)
    if act == "resolve":
        return resolve_selfgap(home, args.id, args.cr_id, getattr(args, "slug", None))
    if act == "reject":
        rec = load_record(home, args.id)
        if rec.get("status") not in {"candidate", "accepted"}:
            raise AuditError(f"仅 status=candidate / accepted 可手动 reject（当前 {rec.get('status')}）")
        reason = str(args.reason or "").strip()
        if not reason:
            raise AuditError("手动 reject 必须提供 --reason（“不需要改造、维持现状”也是正式有效结论）")
        by = str(args.approved_by or "user")
        if contains_secret(reason) or contains_secret(by):
            raise AuditError("reject 理由或确认人标识疑似包含密钥/凭据，已拒绝且原文不落盘")
        if has_private_abs_path(reason):
            raise AuditError("reject 理由不得包含绝对路径 / 用户目录 / file://，请改用相对定位描述")
        reject_record(rec, "manual", [reason], extra={"rejected_by": by})
        save_record(home, rec)
        print(json.dumps({"id": rec["id"], "status": "rejected", "reject": rec["reject"]}, ensure_ascii=False, indent=2))
        return 0
    if act == "list":
        rows = [_summary_row(r) for r in list_records(home)]
        if args.status:
            if args.status not in SELFGAP_STATUSES:
                raise AuditError("status 过滤只能是: " + " / ".join(SELFGAP_STATUSES))
            rows = [r for r in rows if r["status"] == args.status]
        print(json.dumps({"count": len(rows), "records": rows,
                          "note": "自身缺口记录只写本仓库 learning/selfgaps/（运行态，已 gitignore）；"
                                  "未反证的线索不得记为缺口，selfgap 不会自动修改代码/规则/门禁"},
                         ensure_ascii=False, indent=2))
        return 0
    if act == "show":
        rec = load_record(home, args.id)
        print(json.dumps(rec, ensure_ascii=False, indent=2))
        return 0
    raise AuditError(f"未知 selfgap 子命令: {act}")


__all__ = ["cmd_selfgap", "gap_hash"]
