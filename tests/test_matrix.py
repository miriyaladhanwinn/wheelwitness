"""Contract checks for whole releases, including split and merged variants."""
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from demo.make_wheels import make_wheel
from src.wheelwitness import matrix
from src.wheelwitness.cli import main

LINUX = "cp312-cp312-manylinux_2_28_aarch64"
WINDOWS = "cp312-cp312-win_amd64"
MAC = "cp312-cp312-macosx_11_0_arm64"
BOTH = LINUX + ".win_amd64"


class MatrixTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.old = self.root / "old wheels"
        self.new = self.root / "new wheels"
        self.old.mkdir()
        self.new.mkdir()

    def run_cli(self, *args, code=0, style="json"):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            actual = main(["--matrix", str(self.old), str(self.new), "--format", style, *args])
        self.assertEqual(code, actual, out.getvalue() + err.getvalue())
        self.assertFalse(err.getvalue())
        if style != "json" or "--output" in args:
            return out.getvalue()
        report = json.loads(out.getvalue())
        self.assertEqual(("pass", "fail", "error")[code], report["gate"])
        return report

    def test_lost_build_and_matching_build_regression(self):
        make_wheel(self.old, "1.0", tags=WINDOWS)
        old = make_wheel(self.old, "1.0", tags=LINUX)
        new = make_wheel(self.new, "1.1", tags=LINUX, entries="")
        make_wheel(self.new, "1.1", tags=MAC)
        result = self.run_cli(code=1)
        self.assertEqual([("entry-point-removed", LINUX + "::console_scripts:demo"),
                          ("wheel-tag-removed", WINDOWS)],
                         [(f["rule"], f["subject"]) for f in result["findings"]])
        info = result["matrix"]
        self.assertEqual([WINDOWS], info["removed_tags"])
        self.assertEqual([MAC], info["added_tags"])
        self.assertEqual([{"baseline": old.name, "candidate": new.name, "tags": [LINUX]}], info["pairs"])
        self.assertNotIn(str(self.root), json.dumps(result))

    def test_split_tags_do_not_look_like_losses(self):
        make_wheel(self.old, "1.0", tags=BOTH)
        make_wheel(self.new, "1.1", tags=WINDOWS)
        make_wheel(self.new, "1.1", tags=LINUX)
        report = self.run_cli("--strict", "--require-tag", WINDOWS.upper())
        self.assertEqual([], report["findings"])
        self.assertEqual(2, len(report["matrix"]["pairs"]))

    def test_merged_wheel_is_checked_once_for_required_files(self):
        for tag in (LINUX, WINDOWS):
            make_wheel(self.old, "1.0", tags=tag)
        make_wheel(self.new, "1.1", tags=BOTH)
        report = self.run_cli("--require-path", "pkg/template", code=1)
        self.assertEqual([f"{LINUX},{WINDOWS}::pkg/template"], [f["subject"] for f in report["findings"]])
        self.assertEqual(2, len(report["matrix"]["pairs"]))

    def test_multi_tag_pair_runs_once(self):
        make_wheel(self.old, "1.0", tags=BOTH)
        make_wheel(self.new, "1.1", tags=BOTH, entries="")
        report = self.run_cli(code=1)
        self.assertEqual([LINUX, WINDOWS], report["matrix"]["pairs"][0]["tags"])
        self.assertEqual([f"{LINUX},{WINDOWS}::console_scripts:demo"],
                         [f["subject"] for f in report["findings"]])

    def test_required_tag_missing_from_both_and_new_build_missing_file(self):
        make_wheel(self.old, "1.0", tags=LINUX)
        make_wheel(self.new, "1.1", tags=LINUX)
        make_wheel(self.new, "1.1", tags=MAC, files={})
        result = self.run_cli("--require-path", "demo/__init__.py", "--require-tag", WINDOWS,
                              "--require-tag", WINDOWS, code=1)
        self.assertEqual([("required-path-missing", MAC + "::demo/__init__.py"),
                          ("required-tag-missing", WINDOWS)],
                         [(f["rule"], f["subject"]) for f in result["findings"]])

    def test_required_loss_has_no_duplicate_removal(self):
        make_wheel(self.old, "1.0", tags=LINUX)
        make_wheel(self.new, "1.1", tags=MAC)
        result = self.run_cli("--require-tag", LINUX, code=1)
        self.assertEqual(["required-tag-missing"], [f["rule"] for f in result["findings"]])
        self.assertEqual([], result["matrix"]["pairs"])
        self.assertIn("No shared tags", self.run_cli(code=1, style="markdown"))

    def test_waiver_only_applies_to_the_named_variant(self):
        for tag in (LINUX, WINDOWS):
            make_wheel(self.old, "1.0", tags=tag)
            make_wheel(self.new, "1.1", tags=tag, entries="")
        policy = self.root / "policy.json"
        policy.write_text(json.dumps({"waivers": [{
            "rule": "entry-point-removed", "subject": WINDOWS + "::console_scripts:demo",
            "reason": "retired Windows launcher", "expires": "2027-01-01",
        }]}), encoding="utf-8")
        args = ("--as-of", "2027-01-01", "--waivers", str(policy))
        report = self.run_cli(*args, code=1)
        self.assertEqual([None, "retired Windows launcher"], [f["waiver"] for f in report["findings"]])
        text = self.run_cli(*args, "--quiet", style="text", code=1)
        self.assertIn(LINUX, text)
        self.assertNotIn(WINDOWS, text)

    def test_strict_version_and_format_are_release_wide(self):
        for tag in (LINUX, WINDOWS):
            make_wheel(self.old, "2.0", tags=tag)
            make_wheel(self.new, "1.1", tags=tag)
        self.assertEqual(["version-not-increased"], [f["rule"] for f in self.run_cli()["findings"]])
        self.assertIn("Compared pairs: 2", self.run_cli("--strict", style="text", code=1))
        dest = self.root / "matrix.json"
        self.run_cli("--output", str(dest))
        self.assertEqual(self.run_cli(), json.loads(dest.read_text(encoding="utf-8")))

    def test_stable_order_ignores_sdist_and_subdirectories(self):
        for tag in (WINDOWS, LINUX, MAC):
            make_wheel(self.old, "1.0", tags=tag)
            make_wheel(self.new, "1.1", tags=tag, python=">=3.11")
        make_wheel(self.new / "nested", "2.0", tags=LINUX)
        (self.old / "other.tar.gz").write_bytes(b"unused")
        report = self.run_cli("--python", "3.12")
        self.assertEqual(3, len(report["findings"]))
        self.assertEqual(3, len(self.run_cli("--python", "3.10", code=1)["matrix"]["pairs"]))
        with patch.object(Path, "iterdir", lambda path: reversed(list(path.glob("*")))):
            self.assertEqual(report, self.run_cli("--python", "3.12"))

    def test_invalid_or_empty_directory_is_not_a_policy_failure(self):
        self.assertIn("no .whl", self.run_cli(code=2)["error"])
        self.old = make_wheel(self.old, "1.0")
        self.assertIn("wheel directory", self.run_cli(code=2)["error"])

    def test_mixed_release_versions_and_distributions_rejected(self):
        make_wheel(self.old, "1.0")
        make_wheel(self.new, "1.1", name="other")
        self.assertIn("different distribution", self.run_cli(code=2)["error"])
        make_wheel(self.old, "2.0", tags=MAC)
        self.assertIn("one distribution and version", self.run_cli(code=2)["error"])

    def test_overlapping_builds_are_ambiguous_even_for_compressed_tags(self):
        make_wheel(self.old, "1.0", tags=BOTH)
        make_wheel(self.old, "1.0", tags=LINUX)
        make_wheel(self.new, "1.1", tags=MAC)
        self.assertIn("ambiguous tag " + LINUX, self.run_cli(code=2)["error"])

    def test_new_build_is_validated_even_without_shared_tags(self):
        make_wheel(self.old, "1.0", tags=LINUX)
        bad = make_wheel(self.new, "1.1", tags=MAC)
        bad.write_bytes(b"broken wheel")
        self.assertIn(bad.name, self.run_cli(code=2)["error"])

    def test_matrix_limits_and_symlink_checks(self):
        make_wheel(self.old, "1.0", tags=LINUX)
        make_wheel(self.new, "1.1", tags=MAC)
        with patch.object(matrix, "MAX_WHEELS", 0):
            self.assertIn("wheels per release", self.run_cli(code=2)["error"])
        with patch.object(matrix, "MAX_PATHS", 0):
            self.assertIn("installed paths", self.run_cli(code=2)["error"])
        with patch.object(Path, "is_symlink", return_value=True):
            self.assertIn("non-symlink", self.run_cli(code=2)["error"])

    def test_reject_ambiguous_required_tags(self):
        make_wheel(self.old, "1.0")
        make_wheel(self.new, "1.1")
        for tag in ("", "cp312", "cp312-*-any", "py2.py3-none-any", "py3-none-", "a-b-c-d", "a-b-c\n"):
            with self.subTest(tag=tag):
                self.assertIn("exact", self.run_cli("--require-tag", tag, code=2)["error"])

    def test_requiring_a_tag_in_pair_mode_is_an_error(self):
        output = StringIO()
        with redirect_stdout(output):
            code = main(["a.whl", "b.whl", "--format", "json", "--require-tag", LINUX])
        self.assertEqual(2, code)
        self.assertIn("requires --matrix", json.loads(output.getvalue())["error"])
