#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""intake 沙盒仓库复制回归：根级运行态目录忽略、校准基线保留、目标状态叠加（对应 selfgap 任务单 SG-20261229-103834-7c51）。"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HOME = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HOME / "tools"))

from auditlib import intake_sandbox as sb  # noqa: E402


class SandboxCopyIgnoreTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.repo = self.tmp / "tool_home"
        self.home = self.tmp / "custom_home"
        for base in (self.repo, self.home):
            base.mkdir(parents=True)

        # 应在沙盒副本中排除的根级运行态目录（模拟大体积本地历史档案）
        self._put(self.repo / "audits" / "old-slug" / "scores.json", '{"big": true}')
        self._put(self.repo / "audits" / "ai-audit" / "evidence.jsonl", "{}\n")
        self._put(self.repo / "learning" / "selfgaps" / "SG-1.json", "{}")
        self._put(self.repo / "learning" / "selfgaps" / "reviews.jsonl", "{}\n")

        # 必须保留的文件：源码、规则、术语基线与 bench 校准基线（含 .bench-home/audits！）
        self._put(self.repo / "tools" / "auditlib" / "keep.py", "VALUE = 1\n")
        self._put(self.repo / "tests" / "test_keep.py", "def test_ok():\n    assert True\n")
        self._put(self.repo / "rubric" / "rubric.v1.json", '{"version": "1"}')
        self._put(self.repo / "rubric" / "acceptance.v1.json", '{"v": 1}')
        self._put(self.repo / "config.json", '{"k": 1}')
        self._put(self.repo / "learning" / "glossary.jsonl", '{"en": "base"}\n')
        self._put(self.repo / "learning" / "lessons.jsonl", '{"id": "l1"}\n')
        self._put(self.repo / "bench_work" / "calibration.json", '{"calibrated": true}')
        self._put(self.repo / "bench_work" / ".bench-home" / "audits" / "cal" / "scores.json", '{"cal": 1}')
        # 非根级的同名目录不在本规则排除范围内（只忽略根级 audits 与 learning/selfgaps）
        self._put(self.repo / "vendor_demo" / "audits" / "keep.txt", "nested-audits")

        # 自定义 --home 的状态文件用于叠加覆盖
        self._put(self.home / "learning" / "glossary.jsonl", '{"en": "overlaid"}\n')
        self._put(self.home / "learning" / "lessons.jsonl", '{"id": "home-lesson"}\n')
        self._put(self.home / "rubric" / "rubric.v1.json", '{"version": "overlaid"}')

    def tearDown(self):
        self._tmp.cleanup()

    @staticmethod
    def _put(p: Path, content: str) -> None:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")

    def test_copy_sandbox_tree_skips_only_root_runtime_dirs_and_keeps_calibration(self):
        work = self.tmp / "work"
        with mock.patch.object(sb, "TOOL_HOME", self.repo):
            info = sb._copy_sandbox_tree(self.home, work)

        # 根级运行态目录未进入沙盒副本
        self.assertFalse((work / "audits").exists(), "根级 audits/ 不应复制进沙盒")
        self.assertFalse((work / "learning" / "selfgaps").exists(), "learning/selfgaps/ 不应复制进沙盒")

        # bench 校准基线（bench_work/.bench-home/audits）与源码完整保留
        self.assertTrue((work / "bench_work" / ".bench-home" / "audits" / "cal" / "scores.json").is_file())
        self.assertTrue((work / "bench_work" / "calibration.json").is_file())
        self.assertTrue(sb._bench_calibration_baseline_available(work))
        self.assertTrue((work / "tools" / "auditlib" / "keep.py").is_file())
        self.assertTrue((work / "vendor_demo" / "audits" / "keep.txt").is_file())

        # 目标 --home 的受控状态文件正确叠加覆盖
        self.assertEqual((work / "learning" / "glossary.jsonl").read_text(encoding="utf-8"), '{"en": "overlaid"}\n')
        self.assertEqual(json.loads((work / "rubric" / "rubric.v1.json").read_text(encoding="utf-8"))["version"], "overlaid")
        self.assertTrue({"learning/glossary.jsonl", "rubric/rubric.v1.json"}.issubset(set(info["overlaid"])))

    def test_ignore_callable_matches_parent_path_not_bare_directory_name(self):
        ign = sb._sandbox_copy_ignore(self.repo)
        # 仓库根：忽略 audits
        self.assertEqual(ign(str(self.repo), ["audits", "tools"]), ["audits"])
        # learning 下：忽略 selfgaps，不忽略 glossary 文件
        self.assertEqual(ign(str(self.repo / "learning"), ["selfgaps", "glossary.jsonl"]), ["selfgaps"])
        # 关键反例：bench_work/.bench-home 下的 audits 绝不能因名字相同而被忽略
        self.assertEqual(ign(str(self.repo / "bench_work" / ".bench-home"), ["audits"]), [])


if __name__ == "__main__":
    unittest.main()
