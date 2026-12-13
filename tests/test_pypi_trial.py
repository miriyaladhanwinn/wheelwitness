"""Exercise the optional PyPI trial with synthetic metadata and no network."""

import hashlib
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from demo import pypi_trial as trial


def wheel(version, tag="py3-none-any"):
    name = f"demo_pkg-{version}-{tag}.whl"
    return {
        "filename": name, "url": "https://files.pythonhosted.org/packages/ab/" + name,
        "packagetype": "bdist_wheel", "size": 4, "yanked": False,
        "digests": {"sha256": hashlib.sha256(b"demo").hexdigest()},
    }


def document(version, files=None, name="Demo.Pkg"):
    return json.dumps({"info": {"name": name, "version": version},
                       "urls": files if files is not None else [wheel(version)]}).encode()


class PyPITrialTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.output = Path(temp.name) / "trial"
        fetch = patch.object(trial, "fetch")
        self.fetch = fetch.start()
        self.addCleanup(fetch.stop)

    def stage(self, tag=""):
        return trial.stage("Demo.Pkg", "1", "2", self.output, tag)

    def test_only_verified_wheels_staged_with_manifest(self):
        self.fetch.side_effect = [document("1", [
            {"packagetype": "sdist"}, wheel("1") | {"yanked": True},
            wheel("1", "py2.py3-none-any"), wheel("1", "cp311-cp311-win_amd64"),
        ]), document("2"), b"demo", b"demo"]
        manifest = self.stage("PY3-NONE-ANY")
        self.assertEqual(self.fetch.call_args_list[0].args[0], "https://pypi.org/pypi/demo-pkg/1/json")
        self.assertEqual(self.fetch.call_count, 4)
        self.assertEqual(manifest, json.loads((self.output / "manifest.json").read_text(encoding="utf-8")))
        self.assertNotIn(b"\r", (self.output / "manifest.json").read_bytes())
        self.assertEqual(manifest["previous"]["skipped"], {"other_tags": 1, "yanked": 1})
        self.assertEqual(manifest["tag"], "py3-none-any")
        for side in ("previous", "candidate"):
            path, = (self.output / side).iterdir()
            self.assertEqual(path.read_bytes(), b"demo")
            self.assertEqual(path.name, manifest[side]["files"][0]["filename"])

    def test_unsafe_or_ambiguous_inputs_fail_before_network(self):
        for args in [("../demo", "1", "2"), ("demo", "1", "1.0"), ("demo", "1", "latest"),
                     ("demo", "1", "2/other")]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                trial.stage(*args, self.output)
        with self.assertRaises(ValueError):
            self.stage("py2.py3-none-any")
        self.output.mkdir()
        with self.assertRaises(ValueError):
            self.stage()
        self.fetch.assert_not_called()

    def test_wrong_identity_or_no_usable_wheels_rejected(self):
        for metadata in [document("1", name="other"), document("2"), document("1", []),
                         document("1", [wheel("1") | {"yanked": True}]), document("1", [wheel("2")]),
                         document("1", [wheel("1"), wheel("1")])]:
            self.fetch.return_value = metadata
            with self.subTest(metadata=metadata), self.assertRaises(ValueError):
                self.stage()
            self.assertFalse(self.output.exists())

    def test_bad_file_metadata_cannot_start_a_wheel_request(self):
        source = wheel("1")
        for bad in [{"size": 0}, {"size": True}, {"filename": "../demo.whl"}, {"digests": {"sha256": "no"}},
                    {"url": source["url"].replace("pythonhosted.org", "example.org")},
                    {"url": source["url"] + "?token=unexpected"}, {"url": wheel("2")["url"]}]:
            self.fetch.reset_mock()
            self.fetch.return_value = document("1", [source | bad])
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.stage()
            self.assertEqual(self.fetch.call_count, 1)
            self.assertFalse(self.output.exists())

    def test_malformed_file_or_yank_data_is_not_treated_as_an_empty_release(self):
        for files in [{"bad": "list"}, [wheel("1") | {"yanked": "false"}]]:
            self.fetch.reset_mock()
            self.fetch.return_value = document("1", files)
            with self.assertRaises(TypeError):
                self.stage()
            self.assertEqual(self.fetch.call_count, 1)
            self.assertFalse(self.output.exists())

    def test_limits_checked_before_wheel_downloads(self):
        for option in [{"MAX_FILES": 1}, {"MAX_DOWNLOAD": 7}]:
            self.fetch.reset_mock()
            self.fetch.side_effect = [document("1"), document("2")]
            with patch.multiple(trial, **option), self.assertRaisesRegex(ValueError, "Trial exceeds"):
                self.stage()
            self.assertEqual(self.fetch.call_count, 2)

    def test_partial_or_changed_download_never_publishes_one_side(self):
        for data in [b"x", b"oops", OSError("network stopped")]:
            self.fetch.side_effect = [document("1"), document("2"), b"demo", data]
            with self.subTest(data=data), self.assertRaises((ValueError, OSError)):
                self.stage()
            self.assertEqual(list(self.output.parent.iterdir()), [])


class PyPIFetchTest(unittest.TestCase):
    @patch.object(trial, "build_opener")
    def test_download_reads_at_most_one_extra_byte(self, opener):
        opener.return_value.open.return_value = io.BytesIO(b"abcdefg")
        with self.assertRaisesRegex(ValueError, "size limit"):
            trial.fetch("https://pypi.org/pypi/demo/1/json", 4)
        opener.assert_called_once_with(trial.NoRedirect)
        self.assertIsNone(trial.NoRedirect().redirect_request(None, None, 302, "", {}, "https://example.org/"))
