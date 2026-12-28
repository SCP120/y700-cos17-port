"""Regression checks for Lenovo partition geometry and HAL inventory."""

import pathlib
import tempfile
import unittest

from scripts import inspect_port

# Verbatim rows from the ZUI 14.0.286 TB-9707F lpdump, 2026-12-27.
LAYOUT = """super: 10555392 .. 12086880: vendor_a (1531488 sectors)
super: 12087296 .. 12089504: odm_a (2208 sectors)
  Name: qti_dynamic_partitions_a
  Maximum size: 8585740288 bytes
"""


class StockInspectionTest(unittest.TestCase):
    def test_stock_budget(self) -> None:
        self.assertEqual(inspect_port.system_budget(LAYOUT), 7800487936)

    def test_incomplete_or_ambiguous_layout(self) -> None:
        for layout in ("", LAYOUT.replace("vendor_a", "vendor_b"), LAYOUT * 2):
            with self.subTest(layout=layout), self.assertRaises(ValueError):
                inspect_port.system_budget(layout)

    def test_fragment_and_main_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = pathlib.Path(temp)
            (root / "manifest").mkdir()
            (root / "manifest.xml").write_text(
                '<manifest type="device"><hal><name>android.hardware.audio</name></hal></manifest>'
            )
            (root / "manifest/boot.xml").write_text(
                '<manifest type="device"><hal><name>android.hardware.boot</name></hal></manifest>'
            )
            self.assertEqual(
                inspect_port.hal_names(root),
                {"android.hardware.audio", "android.hardware.boot"},
            )
