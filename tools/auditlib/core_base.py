#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""core 拆分模块：core_base（由 core.py 按职责拆出，经 core 门面导出）。"""

from __future__ import annotations

import hashlib
import json
import os
import re
import site
import sys

from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path


VERSION = "2.0.0"


def _detect_paths() -> tuple[bool, Path, Path]:
    candidate = Path(__file__).resolve().parents[2]
    if (candidate / "rubric" / "rubric.v1.json").is_file() and (candidate / "tools" / "auditkit.py").is_file():
        return True, candidate, candidate
    asset_candidates = [
        Path(sys.prefix) / "share" / "ai-audit",
        Path(site.USER_BASE) / "share" / "ai-audit",
        candidate,
    ]
    asset_home = next((p for p in asset_candidates if (p / "rubric" / "rubric.v1.json").is_file()), candidate)
    env_home = (os.environ.get("AI_AUDIT_HOME") or "").strip()
    state_home = Path(env_home).expanduser().resolve() if env_home else (Path.home() / ".ai-audit").resolve()
    return False, asset_home, state_home


IS_REPO_CHECKOUT, ASSET_HOME, DEFAULT_STATE_HOME = _detect_paths()
TOOL_HOME = DEFAULT_STATE_HOME


def resolve_asset(home: Path, rel: str) -> Path:
    """优先读 home/rel；仅在非仓库安装态或默认 state home 下回退随包只读资产 ASSET_HOME/rel。"""
    p = home / rel
    if p.exists():
        return p
    allow_fallback = (not IS_REPO_CHECKOUT) or (home.resolve() == DEFAULT_STATE_HOME.resolve())
    if allow_fallback:
        fallback = ASSET_HOME / rel
        if fallback.exists():
            return fallback
    return p


class AuditError(Exception):
    """可预期的用户/数据错误。"""


IGNORE_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "venv", ".venv", "env", "__pycache__",
    ".pytest_cache", ".pytest_tmp", ".mypy_cache", ".ruff_cache", ".tox", ".idea", ".vscode", "bench_work",
    ".next", "dist", "build", "coverage", ".cache", ".eggs", "site-packages",
    ".gradle", ".mvn", "target",
}


CODE_EXTS = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".java", ".go", ".rs",
    ".rb", ".php", ".cs", ".kt", ".swift", ".c", ".cpp", ".h", ".hpp", ".sh",
    ".ps1", ".bat", ".sql",
}


TEXT_EXTS = CODE_EXTS | {
    ".md", ".txt", ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".html",
    ".css", ".xml", ".csv", ".tsv", ".env", ".example", ".rst",
}


CONTENT_OUTPUT_EXTS = {
    ".md", ".txt", ".html", ".docx", ".pdf", ".pptx", ".mp4", ".mov", ".png",
    ".jpg", ".jpeg", ".webp", ".mp3", ".wav", ".csv", ".xlsx",
}


MANIFEST_NAMES = {
    "package.json", "requirements.txt", "pyproject.toml", "setup.py", "setup.cfg",
    "pipfile", "environment.yml", "pom.xml", "build.gradle", "build.gradle.kts",
    "go.mod", "cargo.toml", "composer.json", "gemfile",
}


OUTPUT_DIR_NAMES = {
    "output", "outputs", "out", "result", "results", "report", "reports",
    "generated", "exports", "export", "publish", "published", "articles",
    "deliverables", "产物", "产出", "输出",
}


IGNORE_FILE_NAMES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "uv.lock"}

# 归档/快照目录名（小写，任意层级匹配）：与顶层 OUTPUT_DIR_NAMES 一起构成“生成物/归档目录”。
# 预检的重内容扫描（密钥匹配、JSON 校验、行数统计）跳过它们，避免大型生成物快照把秒级预检拖成分钟级。
SNAPSHOT_DIR_NAMES = {"archive", "archives", "backup", "backups", "snapshot", "snapshots"}


def generated_dir_key(rel: str) -> str | None:
    """若 rel 位于生成物/归档目录内，返回命中的目录前缀（顶层 OUTPUT_DIR_NAMES，或首个 SNAPSHOT_DIR_NAMES 目录段）；否则 None。
    返回值是披露用标签：忽略空段与「.」段（如 src//backup/x.json→src/backup、/src/backup/x.json→src/backup、./out/x.json→out）。"""
    parts = [p for p in rel.split("/") if p and p != "."]
    dirs = parts[:-1]
    if not dirs:
        return None
    if dirs[0].lower() in OUTPUT_DIR_NAMES:
        return dirs[0]
    for i, d in enumerate(dirs):
        if d.lower() in SNAPSHOT_DIR_NAMES:
            return "/".join(parts[: i + 1])
    return None


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def today_str() -> str:
    return datetime.now().astimezone().date().isoformat()


def d(x) -> Decimal:
    return Decimal(str(x))


def round1(x: Decimal) -> float:
    return float(x.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def to_float(x) -> float:
    return float(x)


def load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise AuditError(f"文件不存在: {path}")
    except json.JSONDecodeError as exc:
        raise AuditError(f"JSON 解析失败: {path}: {exc}")


def write_json(path: Path, obj) -> None:
    """原子写入 JSON：先写同目录唯一临时文件，再 os.replace 原子替换，避免并发读到空文件或半截 JSON。"""
    import time as _time
    import uuid as _uuid
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(obj, ensure_ascii=False, indent=2) + "\n"
    tmp = path.parent / f".{path.name}.{os.getpid()}.{_uuid.uuid4().hex[:8]}.tmp"
    try:
        tmp.write_text(data, encoding="utf-8")
        last_err = None
        for _ in range(25):
            try:
                os.replace(tmp, path)
                return
            except PermissionError as exc:  # Windows 下读者短暂占用句柄时重试
                last_err = exc
                _time.sleep(0.02)
        raise last_err or AuditError(f"写入 JSON 失败: {path}")
    finally:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass


def read_text(path: Path, limit: int | None = None) -> str:
    try:
        with path.open("r", encoding="utf-8", errors="replace") as fh:
            if limit is None:
                return fh.read()
            return fh.read(limit)
    except OSError:
        return ""


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def slug_ok_or_raise(slug: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", slug or ""):
        raise AuditError("slug 只能包含字母、数字、点、下划线和连字符，长度 1-64，且不能以符号开头")
    return slug


def home_dir(args) -> Path:
    raw = getattr(args, "home", None)
    if raw:
        return Path(raw).resolve()
    env_home = (os.environ.get("AI_AUDIT_HOME") or "").strip()
    if env_home and not IS_REPO_CHECKOUT:
        return Path(env_home).expanduser().resolve()
    return TOOL_HOME


def audit_dir(home: Path, slug: str) -> Path:
    slug_ok_or_raise(slug)
    return home / "audits" / slug


def iter_files(target: Path):
    """稳定顺序遍历目标目录（只读，忽略依赖/缓存/版本控制目录与符号链接）。"""
    for root, dirs, files in os.walk(target, followlinks=False):
        keep = []
        for name in sorted(dirs):
            p = Path(root) / name
            if name.lower() in IGNORE_DIRS:
                continue
            if p.is_symlink():
                continue
            keep.append(name)
        dirs[:] = keep
        for name in sorted(files):
            p = Path(root) / name
            if p.is_symlink():
                continue
            try:
                if p.is_file():
                    yield p
            except OSError:
                continue


def resolve_target(raw: str) -> Path:
    p = Path(raw).expanduser().resolve()
    if not p.exists() or not p.is_dir():
        raise AuditError(f"目标目录不存在或不是目录: {raw}")
    return p


def count_lines(text: str) -> int:
    if not text:
        return 0
    return text.count("\n") + (0 if text.endswith("\n") else 1)


def test_file_re():
    return re.compile(
        r"(^|/)(tests?|__tests__)/|(^|/)test_[^/]+\.py$|_test\.(py|go|rs)$|"
        r"\.(test|spec)\.(js|jsx|ts|tsx|mjs|cjs)$|[A-Za-z0-9_]Tests?\.(java|kt|cs)$|"
        r"(^|/)conftest\.py$",
        re.IGNORECASE,
    )


def is_test_path(rel: str) -> bool:
    return bool(test_file_re().search(rel))
