#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ai-audit MCP stdio 服务器启动入口（薄壳转发到 auditlib.mcp_server.main）。"""

from __future__ import annotations

import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from auditlib.mcp_server import main, serve  # noqa: E402,F401

if __name__ == "__main__":
    sys.exit(main())
