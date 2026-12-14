"""Exercise the Action's opt-in PyPI mode without using a package index."""

import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from ci import run_action
from demo.make_wheels import make_wheel
from demo.pypi_trial import MAX_DOWNLOAD


class PublicBaselineTest(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.previous = make_wheel(self.root / "before", "1.0").read_bytes()
        self.after = self.root / "local candidate"
        self.candidate = make_wheel(self.after, "1.1")
        self.variables = {
            "WW_PYPI_BASELINE": "Demo==1.0",
            "WW_CANDIDATE": str(self.after),
            "WW_REPORT_ONLY": "true",
            "GITHUB_OUTPUT": str(self.root / "output"),
            "GITHUB_STEP_SUMMARY": str(self.root / "summary"),
        }
        patcher = patch("demo.pypi_trial.fetch")
        self.fetch = patcher.start()
        self.addCleanup(patcher.stop)

    def item(self, tag="py3-none-any", **changes):
        name = f"demo-1.0-{tag}.whl"
        return {
            "filename": name, "size": len(self.previous), "yanked": False,
            "digests": {"sha256": hashlib.sha256(self.previous).hexdigest()},
            "url": "https://files.pythonhosted.org/packages/aa/" + name,
            "packagetype": "bdist_wheel",
        } | changes

    def serve(self, *files, content=None):
        document = {"info": {"name": "demo", "version": "1.0"}, "urls": files or [self.item()]}
        self.fetch.side_effect = [json.dumps(document).encode(), content if content is not None else self.previous]

    def invoke(self, expected, code=None, **options):
        summary, output = self.root / "summary", self.root / "output"
        for dest in (summary, output):
            dest.write_text("", encoding="utf-8")
        with patch.dict(os.environ, self.variables | options, clear=True):
            self.assertEqual(run_action.main(), expected)
        self.assertEqual(output.read_text(encoding="utf-8"), f"exit-code={expected if code is None else code}\n")
        return summary.read_text(encoding="utf-8")

    def test_full_matrix_is_automatic_and_only_public_baseline_is_requested(self):
        self.serve()
        summary = self.invoke(0)
        self.assertIn("Gate: PASS", summary)
        self.assertIn("Compared pairs: 1", summary)
        self.assertIn("verified by size and SHA-256", summary)
        self.assertEqual([call.args[0] for call in self.fetch.call_args_list], [
            "https://pypi.org/pypi/demo/1.0/json", self.item()["url"],
        ])
        self.assertEqual(list(self.after.iterdir()), [self.candidate])

    def test_report_only_carries_required_file_missing_in_both_versions(self):
        self.serve()
        summary = self.invoke(0, code=1, WW_REQUIRED_PATHS="demo/py.typed")
        self.assertIn("required-path-missing", summary)
        self.assertIn("would block an enforced release", summary)
        self.serve()
        self.assertIn("Gate: FAIL", self.invoke(1, WW_REPORT_ONLY="false", WW_REQUIRED_PATHS="demo/py.typed"))

    def test_tag_filters_baseline_only_and_new_builds_still_need_files(self):
        make_wheel(self.after, "1.1", tags="cp312-cp312-win_amd64", files={"demo/other.txt": ""})
        self.serve(self.item(), self.item("cp311-cp311-win_amd64"), self.item(yanked=True))
        summary = self.invoke(0, code=1, WW_PYPI_TAG="PY3-none-any", WW_REQUIRED_PATHS="demo/__init__.py")
        self.assertIn("Selected baseline tag py3-none-any", summary)
        self.assertIn("Skipped 1 yanked and 1 outside", summary)
        self.assertIn("required-path-missing", summary)
        self.assertEqual(self.fetch.call_count, 2)

    def test_bad_configuration_never_contacts_pypi(self):
        for values in (
            {"WW_BASELINE": "path"}, {"WW_PYPI_BASELINE": ""},
            {"WW_BASELINE": "path", "WW_PYPI_BASELINE": "", "WW_PYPI_TAG": "py3-none-any"},
            {"WW_PYPI_BASELINE": "demo"}, {"WW_PYPI_BASELINE": "demo==latest"},
            {"WW_PYPI_BASELINE": "demo>=1.0"}, {"WW_PYPI_BASELINE": "demo===1.0"},
            {"WW_PYPI_BASELINE": "demo==1.*"}, {"WW_PYPI_BASELINE": "https://example.org==1.0"},
            {"WW_PYPI_TAG": "py2.py3-none-any"}, {"WW_CANDIDATE": str(self.candidate)},
            {"WW_CONFIG": str(self.root / "missing.toml")},
            {"WW_CANDIDATE": str(self.root)}, {"WW_MATRIX": "y"},
        ):
            with self.subTest(values=values):
                self.assertIn("invalid input", self.invoke(2, **values))
        self.fetch.assert_not_called()

    def test_network_metadata_and_hash_errors_stop_the_comparison(self):
        self.fetch.side_effect = OSError("disconnected")
        self.assertIn("disconnected", self.invoke(2))
        self.serve(self.item(size=MAX_DOWNLOAD + 1))
        self.assertIn("256 MiB", self.invoke(2))
        self.serve(self.item(url={"url": "invalid"}))
        self.assertIn("Invalid file URL", self.invoke(2))
        self.serve(self.item(yanked=True))
        self.assertIn("No matching", self.invoke(2))
        self.serve(content=b"X" * len(self.previous))
        self.assertIn("SHA-256 mismatch", self.invoke(2))

    def test_no_network_for_local_baseline(self):
        self.assertIn("Gate: PASS", self.invoke(
            0, WW_PYPI_BASELINE="", WW_BASELINE=str(self.root / "before"), WW_MATRIX="true",
        ))
        self.fetch.assert_not_called()

    def test_public_mode_uses_the_local_policy_without_sending_it(self):
        file = self.root / "pyproject.toml"
        file.write_text('[tool.wheelwitness]\nrequired-paths = ["demo/private.txt"]', encoding="utf-8")
        self.serve()
        self.assertIn("demo/private.txt", self.invoke(0, code=1, WW_CONFIG=str(file)))
        self.assertEqual([call.args[0] for call in self.fetch.call_args_list], [
            "https://pypi.org/pypi/demo/1.0/json", self.item()["url"],
        ])

    def test_temporary_files_removed_after_comparison(self):
        self.serve()
        with run_action._baseline("", "demo==1", "", str(self.after)) as (path, _):
            root = Path(path)
            self.assertTrue((root / self.item()["filename"]).is_file())
        self.assertFalse(root.exists())
