"""Verify the Lenovo amplifier driver in the TB-9707F donor kernel."""

import gzip
import struct
import unittest
from pathlib import Path

CONTROL = Path("out/control/boot.img")
TRIAL = Path("out/coloros17-tb9707f-c09-k44/boot.img")


def kernel(image: Path) -> bytes:
    # Legacy Android boot header fields kernel_size and page_size.
    with image.open("rb") as stream:
        header = stream.read(44)
        if header[:8] != b"ANDROID!":
            raise ValueError("Expected Android boot image")
        size = struct.unpack_from("<I", header, 8)[0]
        page = struct.unpack_from("<I", header, 36)[0]
        stream.seek(page)
        payload = stream.read(size)
        if len(payload) != size:
            raise ValueError("Truncated kernel")
        return payload


class AmplifierTest(unittest.TestCase):
    @unittest.skipUnless(
        CONTROL.is_file() and TRIAL.is_file(),
        "Local Lenovo and K44 boot images required",
    )
    def test_k44_preserves_builtin_amplifier(self):
        stock = kernel(CONTROL)
        self.assertTrue(
            stock == kernel(TRIAL), "K44 kernel differs from Lenovo control"
        )
        # Linux kernel/configs.c encloses the gzip stream between these markers.
        start = stock.index(b"IKCFG_ST") + len(b"IKCFG_ST")
        end = stock.index(b"IKCFG_ED", start)
        config = gzip.decompress(stock[start:end]).splitlines()
        self.assertIn(b"CONFIG_SND_SOC_CS35L45_I2C=y", config)
