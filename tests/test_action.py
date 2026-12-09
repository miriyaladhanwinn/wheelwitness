"""The composite action uses this same runner wrapper on GitHub."""
import json
import os
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory
import unittest

from demo.make_wheels import make_wheel

WRAPPER = Path(__file__).resolve().parents[1] / "ci" / "run_action.py"


class ActionBridgeTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix="wheel path ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.before = make_wheel(self.root, "1.0")
        self.output = self.root / "action output.txt"
        self.summary = self.root / "step summary.md"

    def invoke(self, candidate, expected, strict="false", *, report_only="false", comparison_code=None, required_paths="", waivers="", as_of=""):
        env = {
            **os.environ,
            "WW_BASELINE": str(self.before), "WW_CANDIDATE": str(candidate),
            "WW_PYTHON_TARGETS": "3.10 3.11", "WW_STRICT": strict, "WW_WAIVERS": str(waivers), "WW_AS_OF": as_of,
            "WW_REPORT_ONLY": report_only, "WW_REQUIRED_PATHS": required_paths,
            "GITHUB_OUTPUT": str(self.output), "GITHUB_STEP_SUMMARY": str(self.summary),
        }
        done = run([sys.executable, str(WRAPPER)], env=env, capture_output=True, text=True, timeout=10)
        self.assertEqual(expected, done.returncode, done.stderr + done.stdout)
        code = expected if comparison_code is None else comparison_code
        self.assertEqual(f"exit-code={code}\n", self.output.read_text(encoding="utf-8"))
        return self.summary.read_text(encoding="utf-8")

    def test_healthy_wheel_passes_and_writes_summary(self):
        self.assertIn("Gate: PASS", self.invoke(make_wheel(self.root, "1.1"), 0))

    def test_breaks_fail_and_names_are_reported(self):
        self.assertIn("entry-point-removed", self.invoke(make_wheel(self.root, "1.1", entries=""), 1))

    def test_strict_publishes_a_warning_and_fails(self):
        self.assertIn("requirement-added",
                      self.invoke(make_wheel(self.root, "1.1", requirements=("pytest>=8",)), 1, strict="true"))

    def test_invalid_input_is_distinct_from_policy_failure(self):
        self.assertIn("invalid input", self.invoke(self.root / "missing-1.1-py3-none-any.whl", 2))

    def test_report_only_preserves_failure_in_summary_and_output(self):
        summary = self.invoke(make_wheel(self.root, "1.1", entries=""), 0,
                              report_only="true", comparison_code=1)
        self.assertIn("would block an enforced release", summary)
        self.assertIn("entry-point-removed", summary)

    def test_report_only_cannot_hide_a_bad_wheel_path(self):
        summary = self.invoke(self.root / "missing-1.1-py3-none-any.whl", 2, report_only="true")
        self.assertIn("invalid input", summary)
        self.assertNotIn("would block", summary)

    def test_report_only_rejects_a_misspelled_boolean(self):
        self.assertIn("report-only must be true or false",
                      self.invoke(make_wheel(self.root, "1.1"), 2, report_only="yes"))

    def test_report_only_passes_clean_wheels(self):
        summary = self.invoke(make_wheel(self.root, "1.1"), 0, report_only="true")
        self.assertIn("Gate: PASS", summary)
        self.assertNotIn("would block", summary)


    def test_multiline_required_paths_are_reported_in_pilot_mode(self):
        summary = self.invoke(make_wheel(self.root, "1.1"), 0, report_only="true",
                              comparison_code=1, required_paths="demo/Report Template.html\n\ndemo/report.sty\n")
        self.assertIn("required-path-missing", summary)
        self.assertIn("demo/Report Template.html", summary)
        self.assertIn("demo/report.sty", summary)

    def test_invalid_required_path_is_not_suppressed_in_pilot_mode(self):
        self.assertIn("exact relative installed file path",
                      self.invoke(make_wheel(self.root, "1.1"), 2, report_only="true",
                                  required_paths="../outside"))

    def test_replay_date_preserves_waiver_expiry_boundary(self):
        policy = self.root / "policy.json"
        policy.write_text(json.dumps({"waivers": [{
            "rule": "entry-point-removed", "subject": "console_scripts:demo",
            "reason": "documented removal", "expires": "2027-01-01",
        }]}), encoding="utf-8")
        candidate = make_wheel(self.root, "1.1", entries="")
        self.assertIn("documented removal", self.invoke(candidate, 0, waivers=policy, as_of="2027-01-01"))
        self.output.unlink()
        self.summary.unlink()
        expired = self.invoke(candidate, 0, waivers=policy, as_of="2027-01-02",
                              report_only="true", comparison_code=1)
        self.assertIn("waiver-expired", expired)

    def test_invalid_replay_date_is_an_input_error_even_in_report_only(self):
        summary = self.invoke(make_wheel(self.root, "1.1"), 2, as_of="2027-02-29", report_only="true")
        self.assertIn("as-of must be a valid calendar date in YYYY-MM-DD format", summary)
