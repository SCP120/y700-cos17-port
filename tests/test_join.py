"""Offline tests for Media32 volume handling."""

import hashlib
import tempfile
import unittest
from pathlib import Path

from scripts.join import assemble


class PartsTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)
        self.archive = self.path / "demo.zip"
        self.first = self.path / "demo.zip.001"
        self.first.write_bytes(b"first")
        (self.path / "demo.zip.002").write_bytes(b"second")
        (self.path / "PARTS.sha256").write_text(
            "".join(
                f"{hashlib.sha256(data).hexdigest()}  demo.zip.{i:03d}\n"
                for i, data in enumerate([b"first", b"second"], 1)
            )
        )
        (self.path / "ARCHIVE.sha256").write_text(
            hashlib.sha256(b"firstsecond").hexdigest() + "  demo.zip\n"
        )

    def test_join_and_no_overwrite(self):
        assemble(self.path, self.path, check_only=True)
        self.assertFalse(self.archive.exists())
        assemble(self.path, self.path, check_only=False)
        self.assertEqual(self.archive.read_bytes(), b"firstsecond")
        with self.assertRaises(FileExistsError):
            assemble(self.path, self.path, check_only=False)

    def test_corrupt_part(self):
        self.first.write_bytes(b"wrong")
        with self.assertRaisesRegex(ValueError, "001"):
            assemble(self.path, self.path, check_only=False)
        self.assertFalse(self.archive.exists())

    def test_missing_part(self):
        self.first.rename(self.path / "other")
        with self.assertRaises(FileNotFoundError):
            assemble(self.path, self.path, check_only=False)
        self.assertFalse(self.archive.exists())

    def test_wrong_archive_hash(self):
        (self.path / "ARCHIVE.sha256").write_text("bad  demo.zip")
        with self.assertRaisesRegex(ValueError, "Combined"):
            assemble(self.path, self.path, check_only=False)
        self.assertFalse(self.archive.exists())
