#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自身缺口闭环门面：扫描 → 记录 → 独立复核 → 受控任务单 → 凭本仓库改动评审关单。

实现拆分：selfgap_base（核验与存取）、selfgap_scan（只读线索）、selfgap_review（复核/任务单/关单）、
selfgap_cmd（分发）、selfgap_parser（参数装配）。
**全流程不自动修改本仓库代码、规则、门禁或 rubric。**
"""
from __future__ import annotations

from .selfgap_base import *  # noqa: F401,F403
from .selfgap_scan import scan_self_gaps  # noqa: F401
from .selfgap_review import promote_selfgap, resolve_selfgap, review_selfgap  # noqa: F401
from .selfgap_cmd import cmd_selfgap  # noqa: F401
