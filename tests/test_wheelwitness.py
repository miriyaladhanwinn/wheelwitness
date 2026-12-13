from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from zipfile import ZipFile

from demo.make_wheels import make_wheel
from src.wheelwitness.cli import _output
from src.wheelwitness.compare import (
    Waiver,
    apply_waivers,
    compare,
    load_waivers,
    parse_python,
)
from src.wheelwitness.reader import WheelError, read_wheel


class WheelWitnessTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def make(self, v, **kwargs):
        return make_wheel(self.root, v, **kwargs)

    def pair(self, first=None, second=None):
        return read_wheel(self.make("1.0", **(first or {}))), read_wheel(self.make("1.1", **(second or {})))

    def test_unchanged(self):
        self.assertEqual(compare(*self.pair()), [])

    def test_checks_required_paths_even_if_never_shipped(self):
        before, after = self.pair()
        paths = ("demo/report.html", "demo/latex/report.sty", "demo/report.html")
        self.assertEqual([], compare(before, after))
        self.assertEqual(
            [("fail", "required-path-missing", path) for path in sorted(set(paths))],
            [(f.severity, f.rule, f.subject) for f in compare(before, after, required_paths=paths)],
        )

    def test_required_path_uses_exact_installed_name(self):
        path = "demo/Report Template.html"
        before, after = self.pair(second={"files": {"demo-1.1.data/purelib/" + path: "", "demo/__init__.py": ""}})
        self.assertEqual([], compare(before, after, required_paths=(path,)))
        self.assertEqual("required-path-missing", compare(before, after, required_paths=(path.lower(),))[0].rule)

    def test_required_paths_are_relative_files(self):
        for path in ("", "/absolute", "demo/../x", "demo//x", "demo/", "demo\\x", "C:/x"):
            with self.subTest(path=path), self.assertRaisesRegex(WheelError, "exact relative"):
                compare(*self.pair(), required_paths=(path,))

    def test_required_path_upgrades_a_generic_removal_to_one_failure(self):
        path = "demo/required.json"
        result = compare(*self.pair({"files": {"demo/__init__.py": "", path: ""}}), required_paths=(path,))
        self.assertEqual([("required-path-missing", path)], [(f.rule, f.subject) for f in result])

    def test_requires_python_target_loss(self):
        results = compare(*self.pair(second={"python": ">=3.11"}), ("3.10.13", "3.11.0"))
        self.assertIn(("python-target-dropped", "3.10.13", "fail"), {(r.rule,r.subject,r.severity) for r in results})
        self.assertNotIn("3.11.0", [r.subject for r in results])

    def test_sampled_requirements_change_warning(self):
        results = compare(*self.pair(second={"python": ">=3.10.1"}), ("3.11.0",))
        self.assertEqual(["python-spec-changed"], [r.rule for r in results])

    def test_extra_and_entry_point_loss(self):
        results = compare(*self.pair({"extras": ("A_B",)}, {"entries": ""}))
        self.assertEqual({"entry-point-removed","extra-removed"}, {r.rule for r in results})
        self.assertIn("a-b", [r.subject for r in results])

    def test_changed_entry_target_and_case(self):
        entry = "[console_scripts]\nDemoTool = demo:main\n"
        next_entry = "[console_scripts]\nDemoTool = demo:run\n"
        results = compare(*self.pair({"entries": entry}, {"entries": next_entry}))
        self.assertEqual(("warn", "entry-point-changed", "console_scripts:DemoTool"),
                         (results[0].severity, results[0].rule, results[0].subject))

    def test_typing_and_installed_data(self):
        results = compare(*self.pair({"files": {"demo-1.0.data/purelib/demo/py.typed":"","demo/sample.json":"{}"}},
                                     {"files": {"demo/__init__.py":""}}))
        self.assertEqual({"typing-marker-removed","installed-path-removed"}, {r.rule for r in results})

    def test_missing_stubs_block_even_with_marker_present(self):
        results = compare(*self.pair(
            {"files": {"demo/core.pyi": "", "demo/sub.pyi": "", "demo/py.typed": "", "demo/data.txt": ""}},
            {"files": {"demo/sub.pyi": "", "demo/py.typed": ""}},
        ))
        self.assertEqual(
            [("fail", "typing-stub-removed", "demo/core.pyi"),
             ("warn", "installed-path-removed", "demo/data.txt")],
            [(r.severity, r.rule, r.subject) for r in results],
        )

    def test_retained_and_added_stubs_do_not_block(self):
        results = compare(*self.pair(
            {"files": {"demo/core.pyi": "", "demo/py.typed": ""}},
            {"files": {"demo/core.pyi": "x: int", "demo/py.typed": "", "demo/new.pyi": ""}},
        ))
        self.assertEqual([], results)

    def test_only_matched_generated_assets_are_grouped(self):
        old_js = "demo/ui/assets/main-OLDHASH1.js"
        old_css = "demo/ui/assets/theme-OLDHASH2.css"
        missing = "demo/ui/assets/widget-OLDHASH3.js"
        outside = "demo/main-OLDHASH1.js"
        before, after = self.pair(
            {"files": dict.fromkeys((old_js, old_css, missing, outside), "")},
            {"files": dict.fromkeys(("demo/ui/assets/main-NEWHASH1.js",
                                     "demo/ui/assets/theme-NEWHASH2.css",
                                     "demo/ui/assets/widget-NEWHASH3.css",
                                     "demo/main-NEWHASH1.js"), "")},
        )
        findings = compare(before, after)
        grouped = [f for f in findings if f.rule == "generated-assets-rehashed"]
        self.assertEqual(1, len(grouped))
        self.assertEqual(("warn", "demo/ui/assets"), (grouped[0].severity, grouped[0].subject))
        self.assertIn("2 JS/CSS", grouped[0].detail)
        self.assertEqual({missing, outside}, {f.subject for f in findings if f.rule == "installed-path-removed"})
        self.assertEqual({old_js, old_css, missing, outside},
                         {f.subject for f in compare(before, after, group_assets=False)})

    def test_ambiguous_generations_are_not_grouped(self):
        old = "demo/assets/app-OLDHASH1.js"
        retained = "demo/assets/app-OLDHASH2.js"
        after = "demo/assets/app-NEWHASH1.js"
        results = compare(*self.pair(
            {"files": {old: "", retained: ""}},
            {"files": {retained: "", after: ""}},
        ))
        self.assertEqual([("installed-path-removed", old)], [(f.rule, f.subject) for f in results])

    def test_identical_hashed_filename_is_not_reported(self):
        path = "demo/assets/app-BUILD001.css"
        self.assertEqual([], compare(*self.pair({"files": {path: ""}}, {"files": {path: ""}})))

    def test_wheel_variant_mismatch(self):
        with self.assertRaisesRegex(WheelError, "tags do not overlap"):
            compare(*self.pair(second={"tags": "cp311-cp311-manylinux_2_17_x86_64"}))

    def test_partially_removed_tag(self):
        results = compare(*self.pair({"tags": "py2.py3-none-any"}))
        self.assertEqual("py2-none-any", results[0].subject)

    def test_project_mismatch(self):
        with self.assertRaisesRegex(WheelError, "different distribution"):
            compare(*self.pair(second={"name": "other"}))

    def test_requirements_are_canonicalized(self):
        self.assertEqual([], compare(*self.pair({"requirements": ("Some_Pkg[speed]>=1",)},
                                               {"requirements": ("some-pkg[speed]>=1",)})))

    def test_requirement_change_is_review_not_failure(self):
        results = compare(*self.pair({"requirements": ("pytest>=8",)}, {"requirements": ("pytest>=9",)}))
        self.assertEqual({"requirement-added","requirement-removed"}, {r.rule for r in results})
        self.assertTrue(all(r.severity == "warn" for r in results))

    def test_does_not_execute_artifact(self):
        wheel = read_wheel(self.make("1.0"))
        self.assertIn("demo/__init__.py", wheel.installed_paths)

    def test_reject_traversal_and_installed_collision(self):
        for members, message in [
            ({"../README": "x"}, "unsafe"),
            ({"demo/__init__.py": "", "demo-1.0.data/platlib/demo/__init__.py": ""}, "duplicate installed"),
        ]:
            with self.subTest(members=members), self.assertRaisesRegex(WheelError, message):
                read_wheel(self.make("1.0", files=members))

    def test_reject_inconsistent_or_broken_metadata(self):
        with self.assertRaisesRegex(WheelError, "ambiguous repeated Name"):
            read_wheel(self.make("1.0", headers={"Name": "demo"}))
        corrupt = self.root / "demo-1.1-py3-none-any.whl"
        corrupt.write_text("not a zip")
        with self.assertRaises(WheelError):
            read_wheel(corrupt)

    def test_missing_or_wrong_tag_is_an_error(self):
        broken = self.root / "demo-1.0-py3-none-any.whl"
        with ZipFile(broken, "w") as archive:
            archive.writestr("demo-1.0.dist-info/METADATA", "Name: demo\nVersion: 1.0\n")
            archive.writestr("demo-1.0.dist-info/WHEEL", "Wheel-Version: 1.0\nTag: py2-none-any\n")
            archive.writestr("demo-1.0.dist-info/RECORD", "")
        with self.assertRaisesRegex(WheelError, "tags disagree"):
            read_wheel(broken)

    def test_reject_inconsistent_dist_info_and_missing_record(self):
        broken = self.root / "demo-1.0-py3-none-any.whl"
        with ZipFile(broken, "w") as archive:
            archive.writestr("wrong-1.0.dist-info/METADATA", "Name: demo")
        with self.assertRaisesRegex(WheelError, "directory disagrees"):
            read_wheel(broken)
        with ZipFile(broken, "w") as archive:
            archive.writestr("demo-1.0.dist-info/METADATA", "Name: demo")
        with self.assertRaisesRegex(WheelError, "missing RECORD"):
            read_wheel(broken)

    def test_valid_and_expired_waiver(self):
        findings = compare(*self.pair(second={"entries": ""}))
        waiver = Waiver("entry-point-removed", "console_scripts:demo", "migration guide shipped", date(2027,1,1))
        accepted = apply_waivers(findings, (waiver,), date(2027,1,1))
        self.assertEqual("migration guide shipped", accepted[0].waiver)
        expired = apply_waivers(findings, (waiver,), date(2027,1,2))
        self.assertIsNone(expired[0].waiver)
        self.assertIn("waiver-expired", {r.rule for r in expired})

    def test_unused_and_duplicate_waiver(self):
        path = self.root / "policy.json"
        row = {"rule":"entry-point-removed","subject":"console_scripts:demo","reason":"reviewed","expires":"2028-01-01"}
        path.write_text(json.dumps({"waivers":[row]}))
        self.assertEqual("waiver-unused", apply_waivers([],load_waivers(path),date(2026,1,1))[0].rule)
        path.write_text(json.dumps({"waivers":[row,row]}))
        with self.assertRaisesRegex(WheelError, "duplicated"):
            load_waivers(path)

    def test_python_targets(self):
        self.assertEqual("3.10.0", parse_python("3.10"))
        self.assertEqual("3.10.13", parse_python("3.10.13"))
        for version in ("3", "3.15rc1", "1!3.10", "3.10.13.2"):
            with self.assertRaises(ValueError):
                parse_python(version)

    def cli(self, before, after, *args):
        return subprocess.run([sys.executable,"-m","src.wheelwitness",str(before),str(after),"--format","json",*args],
                              check=False, text=True,capture_output=True,encoding="utf-8",
                              env={**os.environ, "PYTHONIOENCODING": "utf-8"})

    def test_cli_json_and_exit_codes(self):
        before = self.make("1.0")
        self.assertEqual(0, self.cli(before,self.make("1.1")).returncode)
        failed = self.cli(before,self.make("1.1",entries=""))
        self.assertEqual(1, failed.returncode)
        self.assertEqual(1,json.loads(failed.stdout)["schema_version"])
        invalid = self.cli(before,self.root/"missing.whl")
        self.assertEqual(2, invalid.returncode)
        self.assertEqual("error",json.loads(invalid.stdout)["gate"])

    def test_cli_strict_promotes_warnings(self):
        before, after = self.make("1.0"), self.make("1.1",requirements=("packaging>=24",))
        self.assertEqual(0,self.cli(before,after).returncode)
        self.assertEqual(1,self.cli(before,after,"--strict").returncode)

    def test_redirected_legacy_console_preserves_policy_result(self):
        before = self.make("1.0", files={"demo/λ.pyi": "", "demo/__init__.py": ""})
        for version, files, code in (("1.1", {"demo/λ.pyi": "", "demo/__init__.py": ""}, 0),
                                     ("1.2", {"demo/__init__.py": ""}, 1)):
            after = self.make(version, files=files)
            result = subprocess.run([sys.executable, "-m", "src.wheelwitness", str(before), str(after)],
                                    check=False, text=True, capture_output=True, encoding="ascii",
                                    env={**os.environ, "PYTHONIOENCODING": "ascii"})
            self.assertEqual(code, result.returncode, result.stderr)
            self.assertIn("1.0 -> " + version, result.stdout)
            if code:
                self.assertIn(r"demo/\u03bb.pyi", result.stdout)

    def test_direct_reference_changes_do_not_disclose_urls(self):
        before, after = self.pair({"requirements": ("lib @ https://demo.test/SECRET_X?token=BEFORE_X",)},
                                  {"requirements": ("lib @ https://demo.test/SECRET_X?token=AFTER_X",)})
        findings = compare(before, after)
        self.assertEqual({"requirement-added", "requirement-removed"}, {f.rule for f in findings})
        self.assertEqual({"lib @ <direct URL omitted>"}, {f.subject for f in findings})
        self.assertNotIn("SECRET_X", repr(findings))

    def test_invalid_dependency_error_does_not_disclose_input(self):
        bad = self.make("1.0", requirements=("lib @ https://example.test/SECRET_X ## bad",))
        with self.assertRaisesRegex(WheelError, "^invalid Requires-Dist metadata; details omitted$"):
            read_wheel(bad)

    def test_json_invariant_to_zip_member_order(self):
        before = self.make("1.0", files={"demo/a.py": "", "demo/b.py": "", "demo/py.typed": ""})
        after = self.make("1.1", files={"demo/x.py": "", "demo/y.py": ""}, entries="")
        original = self.cli(before, after)
        for path in (before, after):
            with ZipFile(path) as z:
                members = [(x.filename, z.read(x)) for x in z.infolist()]
            with ZipFile(path, "w") as z:
                for name, content in reversed(members):
                    z.writestr(name, content)
        reordered = self.cli(before, after)
        self.assertEqual((original.returncode, original.stdout), (reordered.returncode, reordered.stdout))

    def test_strict_waiver_replay_checks_expiry_boundary(self):
        before = self.make("1.0")
        after = self.make("1.1", requirements=("packaging>=24",))
        path = self.root / "policy.json"
        path.write_text(json.dumps({"waivers": [{"rule": "requirement-added", "subject": "packaging>=24",
                       "reason": "verified compatibility", "expires": "2027-01-01"}]}))
        actual = self.cli(before, after, "--strict", "--waivers", str(path), "--as-of", "2027-01-01")
        self.assertEqual(0, actual.returncode)
        self.assertEqual("verified compatibility", json.loads(actual.stdout)["findings"][0]["waiver"])
        expired = self.cli(before, after, "--strict", "--waivers", str(path), "--as-of", "2027-01-02")
        self.assertEqual(1, expired.returncode)
        self.assertIn("waiver-expired", {r["rule"] for r in json.loads(expired.stdout)["findings"]})

    def test_markdown_output_escapes_table_and_html(self):
        f={"severity":"warn","rule":"test","subject":"x|y\n<tag>","detail":"`bad`","waiver":None}
        report={"distribution":"demo","baseline":"1","candidate":"2","gate":"pass","python_targets":[],"findings":[f]}
        output = _output(report, "markdown")
        self.assertIn("x&#124;y&#92;u000a&lt;tag&gt;", output)
        self.assertNotIn("<tag>", output)

    def test_version_decrease_only_warns_and_exits_zero(self):
        result = self.cli(self.make("2.0"), self.make("1.0"))
        self.assertEqual(0, result.returncode)
        report = json.loads(result.stdout)
        self.assertEqual("pass", report["gate"])
        self.assertEqual([("warn", "version-not-increased")],
                         [(item["severity"], item["rule"]) for item in report["findings"]])

    def test_quiet_prints_only_blockers_and_summary(self):
        before = self.make("1.0")
        after = self.make("1.1", requirements=("packaging>=24",))
        passed = self.cli(before, after, "--format", "text", "--quiet")
        self.assertEqual(0, passed.returncode)
        self.assertEqual(["WheelWitness: PASS (0 blocking)"], passed.stdout.splitlines())
        failed = self.cli(before, after, "--format", "text", "--quiet",
                          "--require-path", "demo/template.html")
        self.assertEqual(1, failed.returncode)
        self.assertIn("required-path-missing", failed.stdout)
        self.assertNotIn("requirement-added", failed.stdout)
        strict = self.cli(before, after, "--format", "text", "--quiet", "--strict")
        self.assertEqual(1, strict.returncode)
        self.assertIn("requirement-added", strict.stdout)
        invalid = self.cli(before, self.root / "missing.whl", "--format", "text", "--quiet")
        self.assertEqual(2, invalid.returncode)
        self.assertEqual(1, len(invalid.stderr.splitlines()))

    def test_quiet_rejects_structured_formats(self):
        before, after = self.make("1.0"), self.make("1.1")
        result = self.cli(before, after, "--quiet")
        self.assertEqual(2, result.returncode)
        self.assertIn("--quiet requires --format text", result.stderr)

    def test_output_writes_all_formats_on_pass_and_json_on_failure(self):
        before, after = self.make("1.0"), self.make("1.1")
        for style in ("text", "json", "markdown"):
            with self.subTest(style=style):
                dest = self.root / (style + ".report")
                expected = self.cli(before, after, "--format", style)
                result = self.cli(before, after, "--format", style, "--output", str(dest))
                self.assertEqual(0, result.returncode, result.stderr)
                self.assertEqual(expected.stdout, dest.read_text(encoding="utf-8"))
                self.assertEqual([f"Report written to {dest}"], result.stdout.splitlines())
        dest = self.root / "failed.json"
        result = self.cli(before, after, "--require-path", "demo/template.html", "--output", str(dest))
        self.assertEqual(1, result.returncode)
        self.assertEqual("fail", json.loads(dest.read_text(encoding="utf-8"))["gate"])
        dest = self.root / "invalid.json"
        result = self.cli(before, self.root / "absent.whl", "--output", str(dest))
        self.assertEqual(2, result.returncode)
        self.assertEqual("error", json.loads(dest.read_text(encoding="utf-8"))["gate"])

    def test_output_never_overwrites_an_existing_path(self):
        before, after = self.make("1.0"), self.make("1.1")
        original = before.read_bytes()
        result = self.cli(before, after, "--output", str(before))
        self.assertEqual(2, result.returncode)
        self.assertEqual(original, before.read_bytes())
        self.assertIn("cannot write report", result.stderr)
