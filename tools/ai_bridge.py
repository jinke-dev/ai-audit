#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""跨环境 CLI 包装入口：从任何目录运行都固定把审计档案写到本仓库（ai-audit）的 --home，绝不写进对方项目。

用法示例（在另一个项目的目录里执行，<repo> 为本仓库所在路径）：
  python <repo>/tools/ai_bridge.py precheck
  python <repo>/tools/ai_bridge.py review-change collect
"""

from __future__ import annotations

import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from auditlib.cli import main as cli_main  # noqa: E402
from auditlib.core_base import DEFAULT_STATE_HOME  # noqa: E402

AI_AUDIT_ROOT = DEFAULT_STATE_HOME.resolve()


def build_argv(argv: list[str]) -> list[str]:
    """强制注入 --home DEFAULT_STATE_HOME（若调用方未显式传 --home），保证状态目录归属 ai-audit 而非目标项目。"""
    if "--home" in argv:
        return list(argv)
    return ["--home", str(AI_AUDIT_ROOT), *argv]


def main(argv: list[str] | None = None) -> int:
    raw = sys.argv[1:] if argv is None else argv
    return int(cli_main(build_argv(list(raw))) or 0)


if __name__ == "__main__":
    sys.exit(main())
