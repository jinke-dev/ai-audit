#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""selfgap 复核、落地任务与关单：独立复核（review）→ 受控任务单（promote）→ 凭本仓库改动评审关单（resolve）。

三条硬纪律：
1. 复核人不得是作者，且**同上下文自审（self_same_context）不能给出 pass**——自我进化最容易被自己放水；
2. promote 只写任务单，**绝不自动改本仓库任何代码/规则/门禁**，实施必须由用户明确授权；
3. resolve 必须凭「针对本仓库自身的 diff 模式 review-change 记录」关单
   （approve + 独立复核 + basis=diff_plus_sandbox + 测试全绿 + 沙盒无回归），
   proposal 模式不能关单，同一 cr_id 不得跨缺口重复复用，也不接受拿别的项目的评审记录来关单。
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from .core import AuditError, now_iso
from .review_common import _norm_identity, _norm_independence, _norm_verdict, _validate_common
from .selfgap_base import (
    _append_jsonl_selfgap, contains_secret, gap_hash, iter_strings, list_records,
    load_record, payload_has_abs_path, reject_record, save_record, selfgap_dir, touch,
)

# 涉及门禁/评分口径/测试覆盖的受保护目标：任务单必须显式标注并要求人工确认
_PROTECTED_RE = re.compile(
    r"(rubric/|AGENTS\.md|config\.json|tests/|tools/auditlib/(review_gate|scoring_gates|scoring_validate|"
    r"evaluation_binding|freeze_integrity|selfgap_base)\.py|action\.yml)",
    re.IGNORECASE,
)


def _normalize_findings_found(raw, errors: list) -> list:
    if raw is None:
        return []
    if not isinstance(raw, list):
        errors.append("findings_found 必须是数组（字符串问题描述或对象）")
        return []
    out = []
    for i, x in enumerate(raw, 1):
        if isinstance(x, str) and x.strip():
            out.append(x.strip())
        elif isinstance(x, dict) and x:
            out.append(x)
        else:
            errors.append(f"findings_found[{i}] 必须是非空字符串或对象")
    return out


def review_selfgap(home: Path, gap_id: str, entry: dict) -> int:
    """记录独立复核：pass 需核验通过且哈希一致、复核人非作者且非同上下文自审；reject 须列复核发现。"""
    if not isinstance(entry, dict):
        raise AuditError("复核记录 entry 必须是 JSON 对象")
    rec = load_record(home, gap_id)
    if rec.get("status") != "candidate":
        raise AuditError(f"仅 status=candidate 的自身缺口可记录复核，当前为 {rec.get('status')}；被拒后如需重试请重新 note")

    author = str(rec.get("author") or "").strip()
    if entry.get("author") is not None and _norm_identity(entry.get("author")) != _norm_identity(author):
        raise AuditError("复核记录中的 author 必须与缺口记录的 author 一致，不得更换作者来绕过独立复核")

    doc = {
        "author": author,
        "reviewer": entry.get("reviewer"),
        "reviewer_context": entry.get("reviewer_context"),
        "scope": entry.get("scope"),
        "verdict": entry.get("verdict"),
        "notes": entry.get("notes"),
        "evidence": entry.get("evidence"),
        "independence_level": entry.get("independence_level"),
    }
    # 落盘前对复核全部自由文本（原始字符串值）做密钥与私有绝对路径扫描，原文不回显、不落盘
    review_text_fields = {k: entry.get(k) for k in
                          ("reviewer", "reviewer_context", "scope", "notes", "evidence", "findings_found")}
    if any(contains_secret(s) for s in iter_strings(review_text_fields)):
        raise AuditError(f"selfgap {gap_id} 复核记录疑似包含密钥/令牌等敏感凭据，已拒绝且未写入记录或复核台账（原文不落盘）")
    if payload_has_abs_path(review_text_fields):
        raise AuditError(f"selfgap {gap_id} 复核记录含绝对路径 / 用户目录 / file://，请改用本仓库相对定位后重试（原文未落盘）")

    errors: list[str] = []
    _validate_common(doc, None, errors, f"selfgap {gap_id} 复核", require_independence=True)
    verdict = _norm_verdict(entry.get("verdict"))
    if verdict in {"pass", "reject"}:
        doc["verdict"] = verdict

    findings = _normalize_findings_found(entry.get("findings_found"), errors)
    if verdict == "reject" and not findings:
        errors.append("打回修改（reject）必须在 findings_found 中列出至少一条复核发现")

    cur_hash = gap_hash(rec.get("fields") or {})
    ind = _norm_independence(entry.get("independence_level"))
    if verdict == "pass":
        if (rec.get("checks") or {}).get("passed") is not True:
            errors.append("复核给出 pass 前，缺口必须通过确定性核验（checks.passed=true）")
        if (rec.get("checks") or {}).get("gap_hash") != cur_hash:
            errors.append("当前缺口内容与核验时不一致（gap_hash 不匹配），必须重新 note 后再复核")
        if ind == "self_same_context":
            errors.append("同上下文自审（self_same_context）不能确认自身缺口成立：自我进化不得自查自关，"
                          "请由非作者的独立复核人（至少同模型独立上下文）完成 review")

    if errors:
        raise AuditError("selfgap 复核校验失败: " + "; ".join(errors))

    reviews = rec.setdefault("reviews", [])
    nums = [int(m.group(1)) for r in reviews for m in [re.match(r"SR-(\d+)$", str(r.get("review_id") or ""))] if m]
    n = (max(nums) if nums else 0) + 1
    review_id = f"SR-{n:03d}"
    while review_id in {str(r.get("review_id")) for r in reviews}:
        n += 1
        review_id = f"SR-{n:03d}"

    review = {
        "review_id": review_id, "reviewed_at": now_iso(),
        "author": author, "reviewer": doc["reviewer"], "reviewer_context": doc["reviewer_context"],
        "scope": [str(s).strip() for s in doc["scope"]], "verdict": verdict,
        "notes": doc["notes"], "evidence": [str(s).strip() for s in doc["evidence"]],
        "independence_level": ind, "findings_found": findings, "gap_hash": cur_hash,
        "saved_at": now_iso(),
    }
    reviews.append(review)
    _append_jsonl_selfgap(selfgap_dir(home) / "reviews.jsonl", [review])

    if verdict == "reject":
        reject_record(rec, "review", [f"{review_id} 独立复核打回（reviewer={review['reviewer']}）: {review['notes']}"],
                      extra={"review_id": review_id, "reviewer": review["reviewer"], "findings_found": findings})
        nxt = "缺口已置为 rejected（终态）；如需修正后重试，请用新条目重新 selfgap note"
    else:
        rec["status"] = "accepted"
        touch(rec, "review_pass", f"{review_id} 由 {review['reviewer']}（{ind}）独立复核通过")
        nxt = "可执行 auditkit selfgap promote --id " + gap_id + " 生成受控任务单（仍需用户明确授权才实施）"

    save_record(home, rec)
    print(json.dumps({
        "id": gap_id, "review_id": review_id, "verdict": verdict, "reviewer": review["reviewer"],
        "independence_level": ind, "status": rec["status"], "findings_found_count": len(findings), "next": nxt,
    }, ensure_ascii=False, indent=2))
    return 0


def promote_selfgap(home: Path, gap_id: str) -> int:
    """把已复核通过的缺口转成受控任务单；**不修改任何代码/规则/门禁**，实施需用户明确授权。"""
    rec = load_record(home, gap_id)
    blockers: list[str] = []
    if rec.get("status") != "accepted":
        blockers.append(f"当前状态为 {rec.get('status')}，只有 status=accepted（已独立复核通过）可生成任务单")
    cur_hash = gap_hash(rec.get("fields") or {})
    if (rec.get("checks") or {}).get("passed") is not True:
        blockers.append("确定性核验未通过（checks.passed != true）")
    elif (rec.get("checks") or {}).get("gap_hash") != cur_hash:
        blockers.append("缺口内容在核验后被修改（gap_hash 不匹配），请重新 note")
    latest = (rec.get("reviews") or [None])[-1]
    if not latest:
        blockers.append("缺少独立复核记录（须先运行 auditkit selfgap review）")
    else:
        if _norm_verdict(latest.get("verdict")) != "pass":
            blockers.append(f"最近一次复核结论为 {latest.get('verdict')}，非 pass")
        if latest.get("gap_hash") != cur_hash:
            blockers.append("最近一次复核针对的内容与当前不一致（防调包拦截）")
        if _norm_independence(latest.get("independence_level")) == "self_same_context":
            blockers.append("最近一次复核为同上下文自审，不能作为独立复核凭证")
    if blockers:
        print(json.dumps({"id": gap_id, "promoted": False, "status": rec.get("status"), "blockers": blockers},
                         ensure_ascii=False, indent=2))
        return 1

    fields = rec.get("fields") or {}
    text = " ".join([str(fields.get("proposal") or "")] + [str(x) for x in (fields.get("evidence") or [])])
    protected = sorted({m.group(0) for m in _PROTECTED_RE.finditer(text)})
    task = {
        "schema": "selfgap-task/v1", "gap_id": gap_id, "created_at": now_iso(),
        "kind": fields.get("kind"), "title": fields.get("title"),
        "symptom": fields.get("symptom"), "impact": fields.get("impact"),
        "proposal": fields.get("proposal"), "evidence": fields.get("evidence"),
        "gate_impact": fields.get("gate_impact"), "context": fields.get("context"),
        "touches_protected_targets": protected,
        "auto_apply": False,
        "requires_user_authorization": True,
        "required_gates": [
            "用户明确授权后才可实施（IMPLEMENT），任务单本身不是授权",
            "改动本仓库自身时用 review-change collect → verify（真基线沙盒）→ finalize 评审",
            "必须由非作者独立复核；同上下文自审不算",
            "不得放宽既有门禁、证据等级要求、独立复核或测试覆盖（gate_impact 只能是 none / tighten）",
            "实施后跑 validate（专项档案用 --kind implement）并如实记录未验证范围",
        ],
        "next": "取得用户授权后按任务单实施；完成后用 auditkit selfgap resolve --id <id> --cr-id <本仓库改动评审 cr_id> 关单",
        "note": "本任务单不改动任何文件；selfgap 全流程不会自动修改本仓库代码、规则或门禁。",
    }
    task_path = selfgap_dir(home) / f"{gap_id}.task.json"
    from .core import write_json
    write_json(task_path, task)
    rec["status"] = "promoted"
    rec["task"] = {"path": task_path.relative_to(home).as_posix(), "created_at": task["created_at"],
                   "auto_apply": False, "touches_protected_targets": protected}
    touch(rec, "promoted", "已生成受控任务单（未授权、未改动任何文件）")
    save_record(home, rec)
    print(json.dumps({
        "id": gap_id, "promoted": True, "status": "promoted", "task_file": str(task_path),
        "auto_apply": False, "requires_user_authorization": True,
        "touches_protected_targets": protected, "next": task["next"],
    }, ensure_ascii=False, indent=2))
    return 0


def resolve_selfgap(home: Path, gap_id: str, cr_id: str, slug_arg: str | None = None) -> int:
    """凭「针对本仓库自身的改动评审记录」关单：approve + 独立复核 + 沙盒无回归，缺一不可。"""
    from .change_review_core import resolve_cr_location

    rec = load_record(home, gap_id)
    if rec.get("status") != "promoted":
        raise AuditError(f"仅 status=promoted 的缺口可关单（当前 {rec.get('status')}）；请先 note → review → promote")

    slug, cr = resolve_cr_location(home, cr_id, slug_arg)
    blockers: list[str] = []
    target_raw = str(cr.get("target") or "")
    try:
        same_repo = Path(target_raw).resolve() == home.resolve()
    except OSError:
        same_repo = False
    if not same_repo:
        blockers.append(f"改动评审 {cr_id} 的目标不是本仓库自身（target={target_raw}），不能用别的项目的评审给自身缺口关单")
    if cr.get("mode") != "diff":
        blockers.append(
            f"改动评审 {cr_id} 模式为 {cr.get('mode')}（非 diff）：proposal 模式只审方案、未实施代码改动，禁止给自身缺口关单"
        )
    if cr.get("status") != "finalized":
        blockers.append(f"改动评审 {cr_id} 状态为 {cr.get('status')}（非 finalized），不能关单")
    final = cr.get("final") or {}
    if not final:
        blockers.append(f"改动评审 {cr_id} 尚未 finalize，不能关单")
    else:
        if final.get("verdict") != "approve":
            blockers.append(f"改动评审结论为 {final.get('verdict')}，非 approve，不能关单")
        if final.get("independent_review") is not True:
            blockers.append("改动评审的裁判与作者相同（independent_review 不为 true），不构成独立复核")
        if final.get("basis") != "diff_plus_sandbox":
            blockers.append(f"改动评审依据 basis={final.get('basis')}，非 diff_plus_sandbox（未跑沙盒测试不可关单）")
        if final.get("verified_by_tests") is not True:
            blockers.append("改动评审 verified_by_tests 不为 true（沙盒测试未全绿），自身缺口必须以测试全绿关单")
    v = cr.get("verify") or {}
    if not v.get("ran_after"):
        blockers.append("未完成沙盒回归验证（verify.ran_after 不为 true），不能关单")
    if v.get("regression_free") is not True or v.get("target_unchanged") is not True or v.get("sandbox_deleted") is not True:
        blockers.append(
            "沙盒未证明无新增回归、目标哈希未变或临时副本已删"
            "（regression_free/target_unchanged/sandbox_deleted 须全为 true），不能关单"
        )
    for other in list_records(home):
        if (other.get("id") != gap_id and other.get("status") == "resolved"
                and (other.get("resolution") or {}).get("cr_id") == cr_id):
            blockers.append(f"改动评审 {cr_id} 已被缺口 {other.get('id')} 用于关单，同一评审记录不得跨缺口重复复用")
            break
    if blockers:
        print(json.dumps({"id": gap_id, "resolved": False, "status": rec.get("status"),
                          "cr_id": cr_id, "blockers": blockers}, ensure_ascii=False, indent=2))
        return 1

    rec["status"] = "resolved"
    rec["resolution"] = {
        "resolved_at": now_iso(), "cr_id": cr_id, "slug": slug,
        "final_verdict": final.get("verdict"), "reviewer": final.get("reviewer"),
        "independent_review": final.get("independent_review"),
        "basis": final.get("basis"), "verified_by_tests": final.get("verified_by_tests"),
        "report_md": (cr.get("artifacts") or {}).get("report_md"),
        "note": "关单依据是本仓库自身的改动评审记录；selfgap 自身不修改任何代码或规则。",
    }
    touch(rec, "resolved", f"凭改动评审 {cr_id}（reviewer={final.get('reviewer')}）关单")
    save_record(home, rec)
    print(json.dumps({"id": gap_id, "resolved": True, "status": "resolved", "cr_id": cr_id,
                      "resolution": rec["resolution"]}, ensure_ascii=False, indent=2))
    return 0
