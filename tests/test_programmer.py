"""Exercise the authenticated local TB-9707F fixtures without a tablet."""

import unittest
from pathlib import Path

from cryptography.exceptions import InvalidSignature

from scripts import verify_programmer


class ProgrammerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        paths = list(Path("out/ota").glob("418.*/xbl.elf"))
        if len(paths) != 1:
            raise unittest.SkipTest("Requires a single local 418 QFIL extraction")
        cls.xbl = paths[0].read_bytes()
        cls.programmer = paths[0].with_name("prog_firehose_ddr.elf").read_bytes()

    def test_programmer(self):
        verify_programmer.verify(self.xbl, self.programmer)

    def test_wrong_anchor(self):
        with self.assertRaisesRegex(ValueError, "XBL does not match"):
            verify_programmer.verify(self.programmer, self.programmer)

    def test_modified_code(self):
        # First executable segment offset from the pinned DDR ELF program headers.
        image = bytearray(self.programmer)
        image[12288] ^= 1
        with self.assertRaisesRegex(ValueError, "segment digest"):
            verify_programmer.verify(self.xbl, bytes(image))

    def test_modified_signature(self):
        # Signature follows the 48-byte header, 120-byte metadata and 672-byte table.
        image = bytearray(self.programmer)
        image[4096 + 48 + 120 + 672] ^= 1
        with self.assertRaises(InvalidSignature):
            verify_programmer.verify(self.xbl, bytes(image))
