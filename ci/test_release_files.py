"""Exercise both manual release paths without contacting GitHub or PyPI."""

import hashlib
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import release_files as release


class ReleaseFilesTest(unittest.TestCase):
    version = "1.2.3"
    commit = "1" * 40

    def setUp(self):
        self.project = {"name": "wheelwitness", "version": self.version}
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.target = Path(temporary.name) / "dist"
        self.tags = "v1.2.2\nv1.2.3"
        self.files = {
            "wheelwitness-1.2.3-py3-none-any.whl": b"tested wheel",
            "wheelwitness-1.2.3.tar.gz": b"tested source",
        }
        self.files["SHA256SUMS"] = "".join(
            f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in self.files.items()
        ).encode("ascii")
        self.fail_at = None
        command = patch.object(release, "gh", side_effect=self.gh)
        self.command = command.start()
        self.addCleanup(command.stop)

    def gh(self, *args):
        if args[0] == self.fail_at:
            raise subprocess.CalledProcessError(1, args)
        if args[0] == "api":
            if "/commits/" in args[1]:
                self.assertTrue(args[1].endswith("/commits/v1.2.3"))
                return self.commit
            self.assertIn("--paginate", args)
            return self.tags
        if args[:2] == ("release", "download"):
            self.assertEqual(args[2], "v1.2.3")
            staging = Path(args[args.index("--dir") + 1])
            for name, data in self.files.items():
                (staging / name).write_bytes(data)
        else:
            self.assertEqual(args[:2], ("attestation", "verify"))
            self.assertIn("--deny-self-hosted-runners", args)
            self.assertEqual(args[args.index("--source-digest") + 1], self.commit)
            self.assertEqual(args[args.index("--source-ref") + 1], "refs/heads/main")
            workflow = args[args.index("--signer-workflow") + 1]
            self.assertEqual(workflow, f"{release.REPO}/.github/workflows/check.yml")
        self.assertEqual(args[args.index("--repo") + 1], release.REPO)
        return ""

    def test_reuses_every_verified_byte(self):
        self.assertTrue(release.select(self.project, self.version, self.target))
        verified = {
            Path(call.args[2]).name
            for call in self.command.call_args_list
            if call.args[0] == "attestation"
        }
        self.assertEqual(verified, set(self.files))
        self.assertEqual({f.name: f.read_bytes() for f in self.target.iterdir()}, self.files)

    def test_new_version_builds_when_no_exact_tag_matches(self):
        self.tags = "v1.2.30\nv1.2.3rc1"
        self.assertFalse(release.select(self.project, self.version, self.target))
        self.assertEqual(self.command.call_count, 1)
        self.assertFalse(self.target.exists())

    def test_version_and_output_validated_before_github(self):
        for value in ("", "1.2.4", " 1.2.3", "../1.2.3"):
            with self.assertRaises(ValueError):
                release.select(self.project, value, self.target)
        with self.assertRaises(ValueError):
            release.select(self.project | {"name": "other"}, self.version, self.target)
        self.target.mkdir()
        with self.assertRaises(ValueError):
            release.select(self.project, self.version, self.target)
        self.command.assert_not_called()

    def test_api_and_provenance_failures_do_not_fall_back_to_build(self):
        for step in ("api", "release", "attestation"):
            self.fail_at = step
            with self.subTest(step=step), self.assertRaises(subprocess.CalledProcessError):
                release.select(self.project, self.version, self.target)
            self.assertFalse(self.target.exists())

    def test_missing_extra_and_changed_files_are_rejected(self):
        original = self.files
        for payload in (
            {"SHA256SUMS": b""},
            original | {"extra.whl": b"extra"},
            original | {"wheelwitness-1.2.3.tar.gz": b"changed"},
            original | {"SHA256SUMS": original["SHA256SUMS"] * 2},
        ):
            self.files = payload
            with self.assertRaises(ValueError):
                release.select(self.project, self.version, self.target)
            self.assertFalse(self.target.exists())
