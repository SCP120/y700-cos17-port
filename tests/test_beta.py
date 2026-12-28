"""Offline regression checks for the TB-9707F handoff."""

import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from installer import beta


class ArchiveTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.output = self.root / "package.zip"
        manifest = self.root / "manifest"
        # NIST SHA-256 test message abc.
        sha = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        names = [
            "boot",
            "dtbo",
            "odm",
            "product",
            "recovery",
            "system",
            "system_ext",
            "vbmeta",
            "vbmeta_system",
            "vendor",
        ]
        manifest.write_text("".join(f"{sha} *./{part}.img\n" for part in names))
        for part in names:
            (self.root / f"{part}.img").write_bytes(b"abc")
        patch = mock.patch.object(beta, "MANIFEST", manifest)
        patch.start()
        self.addCleanup(patch.stop)

    def test_allowlist(self):
        (self.root / "private.txt").write_text("excluded")
        beta.pack(self.root, self.output)
        beta.verify(self.output)
        with zipfile.ZipFile(self.output) as archive:
            self.assertNotIn("private.txt", archive.namelist())
        with self.assertRaises(FileExistsError):
            beta.pack(self.root, self.output)

    def test_corruption(self):
        (self.root / "system.img").write_bytes(b"abd")
        beta.pack(self.root, self.output)
        with self.assertRaisesRegex(ValueError, "system.img"):
            beta.verify(self.output)

    def test_extra_member(self):
        beta.pack(self.root, self.output)
        with zipfile.ZipFile(self.output, "a") as archive:
            archive.writestr("../extra", "x")
        with self.assertRaisesRegex(ValueError, "members"):
            beta.verify(self.output)

    def test_incomplete_manifest(self):
        beta.MANIFEST.write_text("")
        with self.assertRaisesRegex(ValueError, "partition"):
            beta.pack(self.root, self.output)


@mock.patch("installer.beta.subprocess.check_output")
class DeviceTest(unittest.TestCase):
    def test_multiple(self, query):
        query.return_value = "List of devices attached\na device\nb device\n"
        with self.assertRaisesRegex(ValueError, "exactly one"):
            beta.preflight()
        query.assert_called_once()

    def test_rejections(self, query):
        for facts in (
            ["TB320FC"],
            ["TB-9707F", "_b"],
            ["TB-9707F", "_a", "1"],
            ["TB-9707F", "_a", "0", "unknown"],
        ):
            query.side_effect = ["List of devices attached\nunit device\n", *facts]
            with self.assertRaisesRegex(ValueError, "Unsupported"):
                beta.preflight()

    def test_queries_only(self, query):
        query.side_effect = [
            "List of devices attached\nunit device\n",
            "TB-9707F",
            "_a",
            "0",
            "TB-9707F_CN_OPEN_USER_Q00024.0_T_ZUI_15.0.418_ST_240116",
        ]
        beta.preflight()
        for call in query.call_args_list[1:]:
            self.assertEqual(
                call.args[0][:-1], ["adb", "-s", "unit", "shell", "getprop"]
            )
