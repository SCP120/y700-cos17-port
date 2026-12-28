"""Route a failed sound trigger factory to the existing per-module handler."""

import hashlib
import pathlib
import struct
import sys
import zipfile
import zlib


def rebuild(
    source: pathlib.Path, destination: pathlib.Path, donor: str = "C09"
) -> None:
    """Change only the two edges that share the vendor retry branch."""
    # Android 36.0.0 dexdump, SoundTriggerModule.attachToHal, PCs 0045..004c.
    if donor == "EX01-C01":
        expected = "748a41df076fcf0716699980cbbe7c0c8c75aafb03da691efceeb299097da175"
        start = 0x47E70E
    elif donor == "C09":
        expected = "016c7b843d52c69531f4713361076b40228f2fe49d0404f76e2bd4f5c7483306"
        start = 0x47E6DA
    else:
        raise ValueError("Unrecognized SoundTrigger donor")
    if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
        raise ValueError(f"Expected unmodified {donor} services.jar")
    with zipfile.ZipFile(source) as jar:
        dex = bytearray(jar.read("classes3.dex"))
        original = bytes.fromhex("2807 0d00 1a02 8e51 7130 8418 2100 28de")
        if dex[start : start + len(original)] != original:
            raise ValueError("Unexpected factory exception handler")
        # Success joins linkToDeath at 004d. The catch logs then throws v0.
        dex[start : start + len(original)] = bytes.fromhex(
            "2808 0d00 1a02 8e51 7130 8418 2100 2700"
        )
        # Standard DEX header signature and checksum regions.
        dex[12:32] = hashlib.sha1(dex[32:]).digest()
        struct.pack_into("<I", dex, 8, zlib.adler32(dex[12:]))
        with zipfile.ZipFile(destination, "x") as output:
            for item in jar.infolist():
                data = dex if item.filename == "classes3.dex" else jar.read(item)
                output.writestr(item, data)


if __name__ == "__main__":
    rebuild(pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), *sys.argv[3:])
