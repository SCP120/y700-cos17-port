"""Check the sparse tail in the TB-9707F vendor Wi-Fi library."""

import hashlib
import struct
import unittest
from pathlib import Path

from scripts.linker_images import BLOCK, Ext4, open_image


class Ext4ReadTest(unittest.TestCase):
    @unittest.skipUnless(
        Path("out/control/vendor.img").is_file(), "Local Lenovo control required"
    )
    def test_wifi_hal_matches_debugfs(self):
        fs = open_image(Path("out/control/vendor.img"))
        with fs.data:
            libs = fs.directory(fs.directory(fs.root)["lib64"])
            data = fs.read(libs["libwifi-hal.so"])
        # debugfs 1.47.2 reports 160 allocated blocks and a 655368-byte inode.
        self.assertEqual(len(data), 655368)
        self.assertEqual(data[-8:], bytes(8))
        self.assertEqual(
            hashlib.sha256(data).hexdigest(),
            "93d84bb8d4c4057db19d634717afead241dd775aae7eb35323bf6d2713484232",
        )

    def test_allocated_extent_must_be_present(self):
        # Minimal EXT4 layout: descriptor in block 1, inode in 2, data in 3.
        data = bytearray(4 * BLOCK)
        struct.pack_into("<H", data, 1080, 0xEF53)
        struct.pack_into("<I", data, 1048, 2)
        struct.pack_into("<I", data, 1064, 1)
        struct.pack_into("<H", data, 1112, 256)
        struct.pack_into("<I", data, BLOCK + 8, 2)
        struct.pack_into("<I", data, 2 * BLOCK + 4, BLOCK + 8)
        struct.pack_into("<4H", data, 2 * BLOCK + 40, 0xF30A, 1, 4, 0)
        struct.pack_into("<IHHI", data, 2 * BLOCK + 52, 0, 1, 0, 3)
        data[-1] = 42
        self.assertEqual(Ext4(bytes(data)).read(1)[-9:], b"\x2a" + bytes(8))
        with self.assertRaisesRegex(ValueError, "Truncated"):
            Ext4(bytes(data[:-1])).read(1)
