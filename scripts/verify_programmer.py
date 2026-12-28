"""Check TB-9707F DDR programmers against Lenovo's authenticated 418 XBL."""

import hashlib
import io
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from elftools.elf.elffile import ELFFile

# Signed Lenovo 418 payload manifest, new_partition_info for xbl.
XBL_BYTES = 3510272
XBL_SHA256 = "1998ee17d72cb84e7526418267436e49161a67a62be8bb87ce01168301a1293a"
# Qualcomm Secure Boot and Image Authentication, MBN v6 hash segment.
HEADER = struct.Struct("<12I")


def verify_image(image: bytes, software_id: int) -> list[bytes]:
    segments = list(ELFFile(io.BytesIO(image)).iter_segments())
    block = segments[1].data()
    fields = HEADER.unpack_from(block)
    if fields[:4] != (5, 6, 0, 0) or fields[10:] != (0, 120):
        raise ValueError("Unexpected Lenovo MBN header")
    if struct.unpack_from("<I", block, HEADER.size + 8)[0] != software_id:
        raise ValueError("Unexpected software ID")
    start = HEADER.size + fields[11]
    end = start + fields[5]
    offset = end + fields[7]
    if offset + fields[9] != len(block):
        raise ValueError("Invalid signature layout")
    expected = b"".join(
        hashlib.sha384(seg.data()).digest()
        if index != 1 and seg["p_filesz"]
        else bytes(48)
        for index, seg in enumerate(segments)
    )
    if block[start:end] != expected:
        raise ValueError("ELF segment digest mismatch")
    chain = []
    # Both Lenovo images have a leaf, an intermediate and a root DER certificate.
    for _ in range(3):
        if block[offset : offset + 2] != b"\x30\x82":
            raise ValueError("Invalid certificate sequence")
        length = 4 + int.from_bytes(block[offset + 2 : offset + 4], "big")
        chain.append(x509.load_der_x509_certificate(block[offset : offset + length]))
        offset += length
    scheme = padding.PSS(
        mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.AUTO
    )
    chain[0].public_key().verify(
        block[end : end + fields[7]], block[:end], scheme, hashes.SHA256()
    )
    return [cert.public_bytes(serialization.Encoding.PEM) for cert in chain]


def verify(xbl: bytes, programmer: bytes) -> None:
    if (
        len(xbl) > XBL_BYTES
        or hashlib.sha256(xbl.ljust(XBL_BYTES, b"\0")).hexdigest() != XBL_SHA256
    ):
        raise ValueError("XBL does not match signed 418 payload")
    trusted = verify_image(xbl, 0)
    candidate = verify_image(programmer, 3)
    if candidate[1:] != trusted[1:]:
        raise ValueError("Lenovo issuers differ from the signed XBL")
    with tempfile.TemporaryDirectory() as work:
        for name, pem in zip(("leaf", "intermediate", "root"), candidate, strict=True):
            (Path(work) / name).write_bytes(pem)
        subprocess.run(
            [
                "openssl",
                "verify",
                "-CAfile",
                "root",
                "-untrusted",
                "intermediate",
                "leaf",
            ],
            cwd=work,
            check=True,
        )


if __name__ == "__main__":
    anchor, target = map(Path, sys.argv[1:])
    content = target.read_bytes()
    verify(anchor.read_bytes(), content)
    print("Verified", target.name, hashlib.sha256(content).hexdigest())
