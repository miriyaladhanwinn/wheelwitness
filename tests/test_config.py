"""A shared release policy should mean the same thing locally and in CI."""

import json
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from demo.make_wheels import make_wheel
from src.wheelwitness.cli import main
from src.wheelwitness.compare import DEFAULT_PYTHON
from src.wheelwitness.config import MAX_BYTES, load_policy

TABLE = "[tool.wheelwitness]\n"
WIN = "cp312-cp312-win_amd64"


class ProjectPolicyTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.config = self.root / "my settings.toml"
        self.before = make_wheel(self.root / "before", "1.0")
        self.after = make_wheel(self.root / "after", "1.1")

    def write(self, text):
        self.config.write_text(TABLE + text, encoding="utf-8")

    def invoke(self, *args, code=0, matrix=False, config=True, style="json"):
        stdout, stderr = StringIO(), StringIO()
        if matrix:
            files = ["--matrix", str(self.before.parent), str(self.after.parent)]
        else:
            files = [str(self.before), str(self.after)]
        flags = ["--config", str(self.config)] if config else []
        with redirect_stdout(stdout), redirect_stderr(stderr):
            status = main(["--format", style, *flags, *args, *files])
        self.assertEqual(status, code, stdout.getvalue() + stderr.getvalue())
        if style == "json":
            self.assertEqual(stderr.getvalue(), "")
            return json.loads(stdout.getvalue())
        return stdout.getvalue() or stderr.getvalue()

    def test_no_implicit_configuration_even_in_a_project_directory(self):
        self.config = self.root / "pyproject.toml"
        self.write('required-paths = ["demo/missing"]')
        previous = Path.cwd()
        try:
            os.chdir(self.root)
            result = self.invoke(config=False)
        finally:
            os.chdir(previous)
        self.assertEqual(result["gate"], "pass")
        self.assertNotIn("policy", result)
        self.assertEqual(self.invoke(code=1)["gate"], "fail")

    def test_other_project_sections_are_ignored_and_default_targets_survive(self):
        self.config.write_text(
            '[project]\nname = "private-project"\n[tool.example]\nstrict = true\n'
            + TABLE + 'required-paths = ["demo/__init__.py"]\n',
            encoding="utf-8",
        )
        result = self.invoke()
        self.assertEqual(result["policy"], {"strict": False, "required_paths": ["demo/__init__.py"]})
        self.assertEqual(result["python_targets"], list(DEFAULT_PYTHON))
        self.assertNotIn("private-project", json.dumps(result))
        self.assertNotIn(str(self.root), json.dumps(result))

    def test_matrix_requirements_are_additive_and_duplicates_are_removed(self):
        self.write('required-paths = ["demo/py.typed", "demo/py.typed"]\n'
                   'required-tags = ["PY3-none-any", "cp312-cp312-win_amd64"]\n'
                   'python-targets = ["3.10", "3.11.8"]')
        result = self.invoke("--require-path=demo/a b.txt", "--require-path=demo/py.typed",
                             "--python=3.10.0", "--python=3.12", "--require-tag=" + WIN,
                             "--require-tag=cp312-cp312-macosx_11_0_arm64", matrix=True, code=1)
        self.assertEqual(result["policy"]["required_paths"], ["demo/py.typed", "demo/a b.txt"])
        self.assertEqual(result["python_targets"], ["3.10.0", "3.11.8", "3.12.0"])
        self.assertEqual(result["matrix"]["required_tags"], ["cp312-cp312-macosx_11_0_arm64", WIN, "py3-none-any"])
        self.assertEqual(len(result["findings"]), 4)
        self.assertEqual({f["rule"] for f in result["findings"]}, {"required-path-missing", "required-tag-missing"})

    def test_new_candidate_build_is_also_checked(self):
        self.write('required-paths = ["demo/__init__.py"]')
        make_wheel(self.after.parent, "1.1", tags=WIN, files={"demo/other.py": ""})
        finding, = self.invoke(matrix=True, code=1)["findings"]
        self.assertEqual(finding["subject"], f"{WIN}::demo/__init__.py")

    def test_pair_mode_rejects_configured_tags(self):
        self.write('required-tags = ["py3-none-any"]')
        self.assertIn("--matrix", self.invoke(code=2)["error"])

    def test_strict_is_enabled_by_either_source_including_quiet_mode(self):
        self.after = make_wheel(self.after.parent, "1.1", requirements=("extra>=1",))
        self.write("strict = false")
        self.assertEqual(self.invoke()["gate"], "pass")
        self.assertTrue(self.invoke("--strict", code=1)["policy"]["strict"])
        self.write("strict = true")
        self.assertTrue(self.invoke(code=1)["policy"]["strict"])
        text = self.invoke("--quiet", style="text", code=1)
        self.assertIn("requirement-added", text)
        self.assertIn("1 blocking", text)

    def test_file_and_flags_have_the_same_effect(self):
        self.write('required-paths = ["demo/λ.pyi"]\npython-targets = ["3.12"]\nstrict = true')
        from_file = self.invoke(code=1)
        from_file.pop("policy")
        self.assertEqual(from_file, self.invoke("--require-path=demo/λ.pyi", "--python=3.12", "--strict",
                                                 config=False, code=1))

    def test_markdown_and_text_explain_successful_requirements(self):
        self.write('required-paths = ["demo/__init__.py"]')
        self.assertIn("Required files: demo/__init__.py", self.invoke(style="text"))
        self.assertIn("Project policy", self.invoke(style="markdown"))
        self.write('required-paths = ["demo/<tag>.txt"]')
        markdown = self.invoke(style="markdown", code=1)
        self.assertNotIn("<tag>", markdown)
        self.assertIn("&lt;tag&gt;", markdown)

    def test_invalid_policy_preserves_json_output_contract(self):
        self.write("requires-path = true")
        destination = self.root / "report.json"
        out = StringIO()
        with redirect_stdout(out):
            code = main(["--config", str(self.config), "--format=json", "--output", str(destination),
                         str(self.before), str(self.after)])
        self.assertEqual(code, 2)
        result = json.loads(destination.read_text(encoding="utf-8"))
        self.assertEqual(result["gate"], "error")
        self.assertIn("unknown [tool.wheelwitness]", result["error"])

    def test_unknown_or_incorrect_fields_fail_closed(self):
        for setting in (
            "strict = 1", 'strict = "true"', 'waivers = "ignore.json"', 'report-only = true',
            'pypi-baseline = "demo==1.0"', 'candidate = "dist"', 'required-paths = "file"',
            'required-tags = ["py2.py3-none-any"]', 'required-tags = ["bad"]',
            'required-paths = ["demo/../file"]', 'required-paths = ["demo/"]',
            'required-paths = ["   "]', 'required-paths = [" file "]', 'required-paths = []',
            'required-paths = ["demo/file", 123]', 'python-targets = [3.12]',
            'python-targets = ["3.12rc1"]', 'python-targets = ["3"]',
            'required-paths = [' + '"a",' * 1025 + ']',
        ):
            with self.subTest(setting=setting[:60]):
                self.write(setting)
                self.assertEqual(self.invoke(code=2)["gate"], "error")

    def test_missing_empty_duplicate_and_non_table_configurations_fail(self):
        self.assertIn("regular TOML file", self.invoke(code=2)["error"])
        for raw in (TABLE, '[project]\nname = "demo"', 'tool = "value"', '[tool]\nwheelwitness = true',
                    '[[tool.wheelwitness]]\nstrict = true', TABLE + 'strict=true\nstrict=false'):
            with self.subTest(raw=raw):
                self.config.write_text(raw, encoding="utf-8")
                self.assertEqual(self.invoke(code=2)["gate"], "error")
        self.write("strict = true")
        self.assertIn("only one", self.invoke("--config", str(self.config), code=2)["error"])
        with self.assertRaisesRegex(ValueError, "regular TOML"):
            load_policy(self.root)

    def test_invalid_utf8_oversize_and_parser_errors_omit_unrelated_metadata(self):
        for data in (b"\xff", b"#" * (MAX_BYTES + 1), b'project.secret="PRIVATE"\nneed = MISSING'):
            self.config.write_bytes(data)
            result = self.invoke(code=2)
            self.assertEqual(result["gate"], "error")
            self.assertNotIn("PRIVATE", result["error"])
