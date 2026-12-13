"""Tests for the repository-only Markdown checker."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from check_links import check


class LinksTest(TestCase):
    def test_relative_and_absolute_links_and_anchors(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            (root / "README.md").write_text(
                "# WheelWitness\n## CLI `--strict`\n## CLI `--strict`\n"
                "[link](https://github.com/miriyaladhanwinn/wheelwitness/blob/main/docs/start.md#using-it)\n"
                "[dir](docs) [external](https://example.org/missing)\n"
                "```md\n[example](missing.md)\n```\n", encoding="utf-8")
            start = root / "docs/start.md"
            start.write_text("# Using it\n[back](../README.md#cli---strict-1)\n[local](#using-it)\n", encoding="utf-8")
            names = {"README.md", "docs/start.md"}
            self.assertEqual(check(root, names), [])
            (root / "README.md").write_text("[absent](docs/Start.md)\n[heading](docs/start.md#missing)\n", encoding="utf-8")
            problems = check(root, names)
            self.assertEqual(len(problems), 3)
            self.assertIn("missing repository path docs/Start.md", problems[0])
            self.assertIn("no heading 'missing'", problems[1])
