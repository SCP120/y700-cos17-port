"""Round-trip and failure tests using small synthetic images."""

import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from scripts.local_build import IMAGES, PATCH, digest, rebuild
from scripts.make_patch import BLOCK, make_patch


class LocalBuildTest(unittest.TestCase):
    def setUp(self) -> None:
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.base = self.root / "backup"
        self.target = self.root / "release"
        self.output = self.root / "new images"
        self.delta = self.root / PATCH
        self.base.mkdir()
        self.target.mkdir()
        for name in IMAGES:
            # Two adjacent changed blocks, an unchanged block and a short final block.
            data = bytes(BLOCK * 3) + b"tail"
            (self.base / name).write_bytes(data)
            (self.target / name).write_bytes(
                b"x" * (BLOCK * 2) + bytes(BLOCK) + b"TAIL"
            )
        for folder, filename, marker in [
            (self.base, "Media28.sha256", "*"),
            (self.target, "SHA256SUMS", " "),
        ]:
            (self.root / filename).write_text(
                "".join(
                    f"{digest(folder / name)} {marker}./{name}\n" for name in IMAGES
                )
            )
        make_patch(self.base, self.target, self.delta)
        self.pin()

    def pin(self) -> None:
        (self.root / "patch.sha256").write_text(f"{digest(self.delta)}  {PATCH}\n")

    def build(self) -> None:
        rebuild(self.base, self.delta, self.output, self.root)

    def test_round_trip(self) -> None:
        before = [digest(self.base / name) for name in IMAGES]
        rebuild(self.base, self.delta, None, self.root)
        self.assertFalse(self.output.exists())
        self.build()
        for name in IMAGES:
            self.assertEqual(
                (self.output / name).read_bytes(), (self.target / name).read_bytes()
            )
        self.assertEqual(before, [digest(self.base / name) for name in IMAGES])
        with self.assertRaises(FileExistsError):
            self.build()

    def test_bad_input(self) -> None:
        (self.base / IMAGES[-1]).write_bytes(b"wrong")
        with self.assertRaisesRegex(ValueError, "mismatched"):
            self.build()
        self.assertFalse(self.output.exists())

    def test_bad_patch(self) -> None:
        self.delta.write_bytes(b"truncated")
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.build()
        self.assertFalse(self.output.exists())

    def test_reject_overlapping_ranges(self) -> None:
        with zipfile.ZipFile(self.delta, "a") as archive:
            archive.writestr(IMAGES[0] + "/1", b"overlap")
        self.pin()
        with self.assertRaisesRegex(ValueError, "range"):
            self.build()
        self.assertFalse(self.output.exists())

    def test_wrong_result(self) -> None:
        (self.root / "SHA256SUMS").write_bytes(
            (self.root / "Media28.sha256").read_bytes()
        )
        with self.assertRaisesRegex(ValueError, "mismatched"):
            self.build()
        self.assertFalse(self.output.exists())

    def test_low_space(self) -> None:
        with patch("scripts.local_build.shutil.disk_usage") as usage:
            usage.return_value.free = 0
            with self.assertRaisesRegex(OSError, "free bytes"):
                self.build()
        self.assertFalse(self.output.exists())
