"""Exercise the public replay verifier without any network access."""
import hashlib
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from demo import replay


class ReplayTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.name = "demo-1.0-py3-none-any.whl"
        self.pin = {"url": replay.HOST + self.name, "size": 4, "sha256": hashlib.sha256(b"demo").hexdigest()}

    def test_offline_replay_only_stages_verified_files(self):
        out = self.root / "verified"
        (self.root / self.name).write_bytes(b"demo")
        (self.root / "extra.whl").write_bytes(b"other")
        with patch.object(replay, "urlopen", side_effect=AssertionError("network access")):
            replay.stage(self.pin, out, self.root)
        self.assertEqual([self.name], [item.name for item in out.iterdir()])
        self.assertEqual(b"demo", (out / self.name).read_bytes())
        with self.assertRaises(FileExistsError):
            replay.stage(self.pin, out, self.root)

    def test_invalid_download_source_is_rejected_before_fetching(self):
        with patch.object(replay, "urlopen", side_effect=AssertionError("network access")):
            for update in [{"url": "https://example.test/" + self.name}, {"size": 20_000_000}]:
                with self.subTest(update=update), self.assertRaises(ValueError):
                    replay.stage(self.pin | update, self.root, None)

    def test_wrong_size_or_digest_leaves_no_staged_file(self):
        out = self.root / "verified"
        for bad in (b"demo!", b"oops", b"x"):
            (self.root / self.name).write_bytes(bad)
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                replay.stage(self.pin, out, self.root)
            self.assertFalse(out.exists())

    def test_lock_has_checks_for_every_project_and_no_duplicates(self):
        lock = json.loads(replay.LOCK.read_text(encoding="utf-8"))
        self.assertEqual(set(replay.CHECKS), set(lock))
        names = set()
        for project, releases in lock.items():
            for version, files in releases.items():
                for pin in files:
                    name = pin["url"].rsplit("/", 1)[-1]
                    self.assertTrue(name.startswith(project.replace("-", "_") + "-" + version + "-"))
                    self.assertNotIn(name, names)
                    names.add(name)
                    self.assertRegex(pin["sha256"], r"^[0-9a-f]{64}$")
                    self.assertTrue(pin["url"].startswith(replay.HOST))
