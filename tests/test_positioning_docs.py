#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""定位回归：首屏必须先讲三条主闭环，不能再次被安全门禁/安全审计叙事盖住。"""
from pathlib import Path
import unittest

HOME = Path(__file__).resolve().parent.parent


class ThreeLoopPositioningTests(unittest.TestCase):
    def test_readme_makes_the_three_loops_primary(self):
        text = (HOME / "README.md").read_text(encoding="utf-8")
        self.assertIn("## 三条主闭环", text)
        for phrase in ("工程化审计", "最小必要改造", "零基础", "教学", "私有项目", "开源"):
            self.assertIn(phrase, text)
        self.assertIn("不是 AI 安全审计", text)
        self.assertLess(text.index("## 三条主闭环"), text.index("## 证据底座"), "门禁只能作底座，不能排在主线前")
        self.assertTrue((HOME / "docs" / "案例-下载目录整理器.md").is_file())
        self.assertTrue((HOME / "docs" / "零基础AI工程化手册.md").is_file())
        self.assertIn("docs/零基础AI工程化手册.md", text)
        for rel in (
            "examples/minimal-engineering/downloads-organizer/before/organize.py",
            "examples/minimal-engineering/downloads-organizer/after/organize_downloads.py",
            "examples/minimal-engineering/downloads-organizer/after/tests/test_organize_downloads.py",
        ):
            self.assertTrue((HOME / rel).is_file(), rel)

    def test_skill_marks_change_review_as_optional_support(self):
        text = (HOME / "skills" / "ai-audit" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("三条主闭环", text)
        self.assertIn("场景一（主场景）", text)
        self.assertIn("场景二（可选支撑）", text)
        self.assertNotIn("场景二：评审“一个改动是否合理”（核心场景）", text)


if __name__ == "__main__":
    unittest.main()
