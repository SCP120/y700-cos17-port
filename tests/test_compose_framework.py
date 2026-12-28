"""Integration checks against the 2026-12-20 control and C.09 donor."""

import contextlib
import hashlib
import io
import pathlib
import tempfile
import unittest
import xml.etree.ElementTree as ET

from scripts import compose_framework, vintf, vintf_erofs


class FrameworkCompositionTest(unittest.TestCase):
    def test_export_preserves_donor_bytes(self) -> None:
        donor = pathlib.Path("scratchpad/exstage/EX01-C01")
        if not (donor / "system.img").is_file():
            self.skipTest("Private C.01 system required")
        # Independent V6 reconstruction from the original XML and control clauses.
        hashes = {
            "compatibility_matrix.7.xml": "89f6fe72acad6938ac2b445f9eb20188cab3c36e057db15f3d4e56e8cd4f314f",
            "compatibility_matrix.device.xml": "151b911769e34712708cb39acfcb9f3fa4e43bee7f2d050d46112ce3e0991c7d",
        }
        with tempfile.TemporaryDirectory() as work:
            output = pathlib.Path(work) / "matrices"
            with contextlib.redirect_stdout(io.StringIO()):
                compose_framework.compose(output, export=donor)
            for name, expected in hashes.items():
                self.assertEqual(
                    hashlib.sha256((output / name).read_bytes()).hexdigest(), expected
                )
            with self.assertRaises(FileExistsError):
                compose_framework.compose(output, export=donor)

    def test_complete_control_and_unchanged_donor_rules(self) -> None:
        with tempfile.TemporaryDirectory() as work:
            output = pathlib.Path(work) / "matrices"
            report = io.StringIO()
            with contextlib.redirect_stdout(report):
                compose_framework.compose(output)
            self.assertIn("75 declarations matched", report.getvalue())
            self.assertIn("Base: 267 checks, 0 mismatches", report.getvalue())
            sources = vintf_erofs.framework_files(vintf.DONOR / "system.img")
            for filename in (
                "compatibility_matrix.device.xml",
                "compatibility_matrix.7.xml",
            ):
                original = ET.fromstring(sources[filename])
                actual = ET.parse(output / filename).getroot()
                self.assertEqual(original.attrib, actual.attrib)
                current = [ET.tostring(child) for child in actual]
                for child in original:
                    current.remove(ET.tostring(child))
                if filename.endswith(".7.xml"):
                    control = ET.parse(vintf.CONTROL / "system/etc/vintf" / filename)
                    required = control.findall("kernel[@version='4.19.325']")
                    self.assertEqual(11, len(required))
                    self.assertEqual(current, [ET.tostring(node) for node in required])
                else:
                    self.assertIn(
                        b"vendor.lenovo.hardware.touchscreen", b"".join(current)
                    )
                    self.assertIn(b"IChargingControl", b"".join(current))
            with self.assertRaises(FileExistsError):
                compose_framework.compose(output)
