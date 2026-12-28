"""Regression checks for unsigned TB-9707F intermediates."""

import gzip
import hashlib
import pathlib
import struct
import tempfile
import unittest
from unittest import mock

from scripts import ramdisk_stage as stage


def _record(name: bytes, data: bytes) -> bytes:
    """Create a minimal root-owned newc record for mutation tests."""
    fields = (1, 0o100644, 0, 0, 1, 0, len(data), 0, 0, 0, 0, len(name) + 1, 0)
    header = b"070701" + b"".join(b"%08x" % n for n in fields) + name + b"\0"
    return header + bytes(-len(header) % 4) + data + bytes(-len(data) % 4)


class ArchiveTest(unittest.TestCase):
    """Ensure unexpected metadata and policy changes fail verification."""

    def test_owner_mode_policy_and_trailer(self) -> None:
        before = (
            _record(b"fstab", b"original")
            + _record(b"sepolicy", b"policy")
            + _record(b"TRAILER!!!", b"")
            + bytes(4)
        )
        after = (
            _record(b"fstab", b"new")
            + _record(b"sepolicy", b"policy")
            + _record(b"TRAILER!!!", b"")
            + bytes(8)
        )
        self.assertEqual(stage.verify_archive(before, after, b"fstab", b"new"), 2)
        for index in (
            21,
            29,
            37,
            after.index(b"policy\0") + 1,
            after.rindex(b"policy"),
            after.index(b"new"),
            -1,
        ):
            with self.subTest(index=index), self.assertRaises(ValueError):
                bad = bytearray(after)
                bad[index] ^= 1
                stage.verify_archive(before, bytes(bad), b"fstab", b"new")

    def test_unpinned_input_and_existing_output(self) -> None:
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.object(stage, "ROOT", pathlib.Path(tmp)),
        ):
            directory = stage.ROOT / "ramdisk"
            directory.mkdir()
            (directory / "fstab.qcom").write_bytes(b"unreviewed")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                stage.stage()
            self.assertFalse(list(directory.glob("*.unsigned")))
            output = directory / "boot.img.unsigned"
            output.write_bytes(b"existing")
            with (
                mock.patch.object(
                    stage, "FSTAB_PIN", hashlib.sha256(b"unreviewed").hexdigest()
                ),
                self.assertRaises(FileExistsError),
            ):
                stage.stage()
            self.assertEqual(output.read_bytes(), b"existing")


class ControlTest(unittest.TestCase):
    """Compare both complete layouts when the private inputs are present."""

    def test_control_payloads(self) -> None:
        table_path = stage.ROOT / "ramdisk/fstab.qcom"
        if not table_path.exists() or not all(
            (stage.ROOT / "control" / f"{kind}.img").exists() for kind in stage.PINS
        ):
            self.skipTest("Local Lineage controls and generated table required")
        table = stage._pinned(table_path, stage.FSTAB_PIN)
        for kind, count in (("boot", 17), ("recovery", 594)):
            with self.subTest(kind=kind):
                control = stage._pinned(
                    stage.ROOT / "control" / f"{kind}.img", stage.PINS[kind]
                )
                result, checked = stage._assemble(control, stage.PATHS[kind], table)
                self.assertEqual(checked, count)
                header = bytearray(result[:4096])
                for start, end in ((16, 20), (576, 596), (1636, 1644)):
                    header[start:end] = control[start:end]
                self.assertEqual(header, control[:4096])
                original_size = struct.unpack_from(">Q", control, len(control) - 52)[0]
                old = stage._sections(control[:original_size])
                new = stage._sections(result)
                self.assertEqual(old[:1] + old[2:], new[:1] + new[2:])
                self.assertEqual(gzip.decompress(new[1]).count(table), 1)
                self.assertEqual(
                    len(result),
                    4096 + sum((len(part) + 4095) // 4096 * 4096 for part in new),
                )
                self.assertNotEqual(control[576:596], result[576:596])
                self.assertEqual(
                    result[-4096:], control[original_size - 4096 : original_size]
                )
