"""The composite action uses this same runner wrapper on GitHub."""
import json
import os
import sys
import unittest
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory

from ci.run_action import _summary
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

    def invoke(self, candidate, expected, strict="false", *, report_only="false", comparison_code=None,
               required_paths="", waivers="", as_of="", matrix="false", required_tags="", config="",
               save="false", temp=None):
        env = {
            **os.environ,
            "WW_PYPI_BASELINE": "", "WW_PYPI_TAG": "", "WW_CONFIG": str(config),
            "WW_BASELINE": str(self.before), "WW_CANDIDATE": str(candidate),
            "WW_PYTHON_TARGETS": "3.10 3.11", "WW_STRICT": strict, "WW_WAIVERS": str(waivers), "WW_AS_OF": as_of,
            "WW_REPORT_ONLY": report_only, "WW_REQUIRED_PATHS": required_paths,
            "WW_SAVE_REPORT": save, "RUNNER_TEMP": str(self.root if temp is None else temp),
            "WW_MATRIX": matrix, "WW_REQUIRED_TAGS": required_tags,
            "GITHUB_OUTPUT": str(self.output), "GITHUB_STEP_SUMMARY": str(self.summary),
        }
        done = run([sys.executable, str(WRAPPER)], check=False, env=env, capture_output=True, text=True, timeout=10)
        self.assertEqual(expected, done.returncode, done.stderr + done.stdout)
        code = expected if comparison_code is None else comparison_code
        lines = self.output.read_text(encoding="utf-8").splitlines()
        self.assertEqual(f"exit-code={code}", lines[0])
        if save.lower() == "true" and code in (0, 1):
            self.assertEqual(2, len(lines))
            self.assertTrue(lines[1].startswith("report-path="))
            self.report = Path(lines[1].partition("=")[2])
            self.assertEqual(self.root.resolve(), self.report.resolve().parent)
            self.assertEqual(".json", self.report.suffix)
            self.assertTrue(self.report.is_file())
        else:
            self.assertEqual(1, len(lines))
        return self.summary.read_text(encoding="utf-8")

    def test_healthy_wheel_passes_and_writes_summary(self):
        self.assertIn("Gate: PASS", self.invoke(make_wheel(self.root, "1.1"), 0))
        self.assertEqual([], list(self.root.glob("*.json")))

    def test_save_report_keeps_the_cli_result_and_the_rendered_gate(self):
        after = make_wheel(self.root, "1.1")
        summary = self.invoke(after, 0, save="true")
        self.assertIn("Gate: PASS", summary)
        first = self.report
        expected = run([sys.executable, "-m", "wheelwitness", "--format=json", "--python=3.10", "--python=3.11",
                        str(self.before), str(after)], check=True, capture_output=True, text=True, timeout=10)
        self.assertEqual(expected.stdout, first.read_text(encoding="utf-8"))
        self.output.unlink()
        self.summary.unlink()
        summary = self.invoke(after, 0, save="true", report_only="true", comparison_code=1,
                              required_paths="demo/<needed>.txt")
        self.assertIn("would block", summary)
        self.assertIn("demo/&lt;needed&gt;.txt", summary)
        self.assertNotEqual(first, self.report)
        self.assertEqual(expected.stdout, first.read_text(encoding="utf-8"))
        result = json.loads(self.report.read_text(encoding="utf-8"))
        self.assertEqual("fail", result["gate"])
        self.assertEqual("demo/<needed>.txt", result["findings"][0]["subject"])

    def test_enforced_failure_also_saves_findings(self):
        self.invoke(make_wheel(self.root, "1.1", entries=""), 1, save="true")
        self.assertEqual("fail", json.loads(self.report.read_text(encoding="utf-8"))["gate"])

    def test_no_report_path_for_invalid_wheel_or_options(self):
        for save, message in [("true", "invalid input"), ("yes", "save-report must be true or false")]:
            with self.subTest(save=save):
                summary = self.invoke(self.root / "missing-1.1-py3-none-any.whl", 2, report_only="true", save=save)
                self.assertIn(message, summary)
                self.assertNotIn("would block", summary)
                self.output.unlink()
                self.summary.unlink()
        self.assertEqual([], list(self.root.glob("*.json")))

    def test_report_write_errors_remain_fatal_in_report_only_mode(self):
        after = make_wheel(self.root, "1.1", entries="")
        for directory in ["", "relative", self.root / "missing", str(self.root) + "\nextra=1"]:
            with self.subTest(directory=directory):
                summary = self.invoke(after, 2, report_only="true", save="true", temp=directory)
                self.assertIn("Cannot save the JSON report", summary)
                self.assertNotIn("would block", summary)
                self.output.unlink()
                self.summary.unlink()

    def test_project_policy_and_explicit_paths_are_both_checked(self):
        config = self.root / "project settings.toml"
        config.write_text('[tool.wheelwitness]\nrequired-paths = ["demo/py.typed"]', encoding="utf-8")
        candidate = make_wheel(self.root, "1.1")
        summary = self.invoke(candidate, 0, config=config, required_paths="demo/other", report_only="true",
                              comparison_code=1)
        self.assertIn("demo/py.typed", summary)
        self.assertIn("demo/other", summary)
        self.assertIn("would block", summary)

    def test_absent_project_policy_fails_in_report_only_mode(self):
        candidate = make_wheel(self.root, "1.1")
        self.assertIn("invalid input", self.invoke(candidate, 2, config=self.root / "absent", report_only="true"))

    def test_summary_preserves_rows_and_gate_within_byte_limit(self):
        row = "| 警告 |" + "λ" * 400 + " |\n"
        report = "Gate: FAIL\n" + row * 1500
        summary = _summary(report)
        self.assertLess(len(summary.encode("utf-8")), 1024 * 1024)
        self.assertTrue(summary.startswith("Gate: FAIL\n" + row))
        self.assertIn(" |\n\n> Summary truncated.", summary)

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

    def test_matrix_trial_keeps_tag_policy_failures_visible(self):
        self.before = self.root / "last release"
        candidate = self.root / "candidate"
        make_wheel(self.before, "1.0")
        make_wheel(candidate, "1.1")
        summary = self.invoke(candidate, 0, matrix="true", report_only="true", comparison_code=1,
                              required_tags="py3-none-any\r\n\n cp312-cp312-win32 \n")
        self.assertIn("required-tag-missing", summary)
        self.assertIn("cp312-cp312-win32", summary)
        self.assertIn("Compared pairs: 1", summary)
        self.assertIn("would block", summary)

    def test_matrix_requires_a_boolean(self):
        summary = self.invoke(self.before, 2, matrix="yes", report_only="true")
        self.assertIn("matrix must be true or false", summary)

    def test_report_only_rejects_malformed_tag_without_rendering_html(self):
        self.before = self.root / "old"
        make_wheel(self.before, "1.0")
        make_wheel(self.root / "new", "1.1")
        summary = self.invoke(self.root / "new", 2, matrix="true", report_only="true",
                              required_tags="<bogus>")
        self.assertIn("&lt;bogus&gt;", summary)
        self.assertNotIn("<bogus>", summary)
