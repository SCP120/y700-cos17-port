"""Check the RAM-only kernel milestone without sending anything to a device."""

import gzip
import struct
import unittest
from pathlib import Path

from scripts import ramdisk_stage as stage


class ProbeTest(unittest.TestCase):
    def test_reject_unverified_init(self):
        with self.assertRaisesRegex(ValueError, "Unverified probe archive"):
            stage.boot_probe(gzip.compress(b"unverified"))

    def test_control_payload(self):
        probe = Path("scratchpad/lead/diag/probe.gz")
        control = Path("out/control/boot.img")
        if not probe.exists() or not control.exists():
            self.skipTest("Requires the local TB-9707F control and tested probe")
        source = control.read_bytes()
        size = struct.unpack_from(">Q", source, len(source) - 52)[0]
        before = stage._sections(source[:size])
        after = stage._sections(stage.boot_probe(probe.read_bytes()))
        self.assertEqual(after[0], before[0])
        self.assertEqual(after[2:], before[2:])
        raw = gzip.decompress(after[1])
        records = stage._entries(raw)
        self.assertEqual([r.name for r in records], [b"init", b"TRAILER!!!"])
        self.assertIn(b"TB-9707F probe reached userspace", raw)
