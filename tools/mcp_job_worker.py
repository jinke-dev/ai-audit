#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MCP 后台任务工作进程启动入口（薄壳转发到 auditlib.mcp_job_worker.main）。"""

from __future__ import annotations

import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from auditlib.mcp_job_worker import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
