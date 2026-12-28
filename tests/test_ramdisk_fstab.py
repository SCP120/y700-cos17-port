"""Check the TB-9707F mount conversion and its file boundaries."""

import pathlib
import subprocess
import sys
import tempfile
import unittest

from scripts import ramdisk_fstab

FLAGS = b"wait,slotselect,avb=vbmeta_system,logical,first_stage_mount"
KEYS = b",avb_keys=/avb/q-gsi.avbpubkey:/avb/r-gsi.avbpubkey:/avb/s-gsi.avbpubkey"
SYSTEM = b"system /system ext4 ro,barrier=1,discard " + FLAGS + KEYS + b"\r\n"
PRODUCT = b" product\t/product ext4\tro,barrier=1,discard " + FLAGS + b" # ext4\n"
EXT = b"system_ext /system_ext ext4 ro,barrier=1,discard " + FLAGS
OTHER = (
    b"# system /system ext4 ro defaults\r\n\n"
    b"vendor /vendor ext4 ro,barrier=1,discard wait,slotselect,avb,logical,first_stage_mount\n"
    b"odm /odm ext4 ro,barrier=1,discard wait,slotselect,avb,logical,first_stage_mount\n"
    b"/dev/metadata /metadata ext4 nodev wait,check,first_stage_mount\n"
    b"/dev/userdata /data f2fs inlinecrypt wait,fileencryption=aes-256-xts\n"
)
SOURCE = SYSTEM + OTHER + PRODUCT + EXT


class RamdiskTest(unittest.TestCase):
    """Exercise the three target rows independently of private images."""

    def test_only_type_and_options_change(self) -> None:
        result = ramdisk_fstab.generate(SOURCE)
        self.assertEqual(
            result,
            b"system /system erofs ro "
            + FLAGS
            + KEYS
            + b"\r\n"
            + OTHER
            + b" product\t/product erofs\tro "
            + FLAGS
            + b" # ext4\n"
            + b"system_ext /system_ext erofs ro "
            + FLAGS,
        )
        self.assertEqual(ramdisk_fstab.generate(result), result)

    def test_rejects_missing_duplicate_or_mismatched_mounts(self) -> None:
        for bad in (
            SOURCE[: -len(EXT)],
            SYSTEM + SOURCE,
            b"alias /system ext4 ro wait\n" + SOURCE,
            SOURCE.replace(b"/product ", b"/vendor "),
            SOURCE + b"\0",
            SOURCE.replace(b"system_ext /system_ext", b"system_ext"),
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                ramdisk_fstab.generate(bad)

    def test_rejects_changed_policy(self) -> None:
        for old, new in (
            (b"avb=vbmeta_system", b"avb"),
            (KEYS, b""),
            (b"q-gsi", b"other"),
            (b",first_stage_mount", b""),
            (b"slotselect,", b""),
            (b"logical,", b""),
            (b"ro,", b"rw,"),
            (b"ext4", b"f2fs"),
            (b"discard", b"discard,nodev"),
        ):
            with self.subTest(old=old), self.assertRaises(ValueError):
                ramdisk_fstab.generate(SOURCE.replace(old, new, 1))

    def test_cli_refuses_overwrite_and_invalid_input(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            source = pathlib.Path(directory) / "fstab.qcom"
            output = source.with_name("converted")
            command = [sys.executable, "-B", ramdisk_fstab.__file__, source, output]
            source.write_bytes(SYSTEM)
            self.assertNotEqual(
                subprocess.run(command, capture_output=True, check=False).returncode, 0
            )
            self.assertFalse(output.exists())
            source.write_bytes(SOURCE)
            subprocess.run(command, check=True)
            self.assertIn(b"/product erofs", output.read_bytes())
            self.assertEqual(source.read_bytes(), SOURCE)
            output.write_bytes(b"existing")
            self.assertNotEqual(
                subprocess.run(command, capture_output=True, check=False).returncode, 0
            )
            self.assertEqual(output.read_bytes(), b"existing")
