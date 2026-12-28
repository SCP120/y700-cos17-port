"""Read only the framework VINTF files in the C.09 EROFS images."""

import ctypes
import ctypes.util
import struct
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import BinaryIO


def inline(stream: BinaryIO, nid: int) -> bytes:
    # EROFS inode slots are 32 bytes. Extended inodes occupy two slots.
    stream.seek(nid * 32)
    form, count, _, _, size = struct.unpack("<4HI", stream.read(12))
    if form not in (4, 5) or size >= 4096:
        raise ValueError(f"Expected flat inline inode {nid}, got {form=} {size=}")
    # A nonempty xattr area starts with a 12-byte header.
    attrs = 12 + (count - 1) * 4 if count else 0
    stream.seek(nid * 32 + (64 if form == 5 else 32) + attrs)
    data = stream.read(size)
    if len(data) != size:
        raise ValueError(f"Truncated inode {nid}")
    return data


def directory(data: bytes) -> dict[str, int]:
    # EROFS dirents precede packed names. First name offset ends the table.
    end = struct.unpack_from("<H", data, 8)[0]
    entries = list(struct.iter_unpack("<QHBB", data[:end]))
    result = {}
    for index, (nid, start, _, _) in enumerate(entries):
        stop = entries[index + 1][1] if index + 1 < len(entries) else len(data)
        name = data[start:stop].rstrip(b"\0").decode()
        if name not in (".", ".."):
            result[name] = nid
    return result


def matrix(stream: BinaryIO, nid: int) -> bytes:
    # C.09 matrices use one zero-padded LZ4 pcluster per compact-index inode.
    stream.seek(nid * 32)
    form, count, _, _, size, blocks = struct.unpack("<4HI4xI", stream.read(20))
    attrs = 12 + (count - 1) * 4 if count else 0
    stream.seek(nid * 32 + (64 if form & 1 else 32) + attrs)
    header, head, span, block = struct.unpack("<QHHI", stream.read(16))
    # Observed compact index flags and first HEAD/NONHEAD pair in all seven XMLs.
    if (
        form not in (6, 7)
        or header != 7 << 32
        or head != 0x1000
        or span != 0x2800 + blocks
        or blocks not in (1, 2)
    ):
        raise ValueError(f"Unexpected matrix layout at {nid}")
    stream.seek(block * 4096)
    data = stream.read(blocks * 4096).lstrip(b"\0")
    library = ctypes.util.find_library("lz4")
    if not library:
        raise RuntimeError("Local liblz4 required")
    decode = ctypes.CDLL(library).LZ4_decompress_safe
    decode.argtypes = (ctypes.c_char_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int)
    output = ctypes.create_string_buffer(size)
    if decode(data, output, len(data), size) != size:
        raise ValueError(f"Incomplete LZ4 matrix at {nid}")
    return output.raw


def framework_files(image: Path) -> dict[str, bytes]:
    with image.open("rb") as stream:
        # EROFS superblock, block size bits, root nid and metadata block.
        stream.seek(1024)
        magic, bits, root, meta = struct.unpack("<I8xBxH24xI", stream.read(44))
        if (magic, bits, meta) != (0xE0F5E1E2, 12, 0):
            raise ValueError(f"Unsupported EROFS layout in {image}")
        entries = directory(inline(stream, root))
        path = ["system"] if image.stem == "system" else []
        for name in [*path, "etc", "vintf"]:
            entries = directory(inline(stream, entries[name]))
        files = directory(inline(stream, entries["manifest"]))
        result = {f"manifest/{k}": inline(stream, n) for k, n in files.items()}
        if "manifest.xml" in entries or image.stem != "product":
            result["manifest.xml"] = inline(stream, entries["manifest.xml"])
        for name, nid in entries.items():
            if name.startswith("compatibility_matrix.") and name.endswith(".xml"):
                result[name] = matrix(stream, nid)
            elif name not in ("manifest", "manifest.xml"):
                raise ValueError(f"Unexpected VINTF entry {name}")
        for name, data in result.items():
            if ET.fromstring(data).get("type") != "framework":
                raise ValueError(f"Unexpected {image.stem}/{name}")
        return result
