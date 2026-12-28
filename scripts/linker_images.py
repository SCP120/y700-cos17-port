"""Selective read-only access to TB-9707F control and C.09 filesystem layouts."""

import ctypes
import ctypes.util
import mmap
import struct
from collections.abc import Iterator
from pathlib import Path

# EXT4 and EROFS on these images both use 4 KiB blocks.
BLOCK = 4096


def u16(data: bytes, offset: int) -> int:
    return struct.unpack_from("<H", data, offset)[0]


def u32(data: bytes, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


class Ext4:
    def __init__(self, data: mmap.mmap | bytes) -> None:
        self.data = data
        self.root = 2
        if u16(data, 1080) != 0xEF53 or u32(data, 1048) != 2:
            raise ValueError("Expected control EXT4")
        self.group = u32(data, 1064)
        self.stride = u16(data, 1112)
        self.descriptor = max(32, u16(data, 1278))

    def extents(self, offset: int) -> Iterator[tuple[int, int, int, int]]:
        magic, count, _, depth = struct.unpack_from("<4H", self.data, offset)
        if magic != 0xF30A:
            raise ValueError("Expected extents")
        for index in range(count):
            entry = offset + 12 * (index + 1)
            if depth:
                yield from self.extents(u32(self.data, entry + 4) * BLOCK)
            else:
                yield struct.unpack_from("<IHHI", self.data, entry)

    def read(self, nid: int) -> bytes:
        group, index = divmod(nid - 1, self.group)
        table = u32(self.data, BLOCK + group * self.descriptor + 8)
        inode = table * BLOCK + index * self.stride
        size = u32(self.data, inode + 4)
        # EXT4 short symlinks store their target inside i_block.
        if u16(self.data, inode) >> 12 == 10 and size < 60:
            return self.data[inode + 40 : inode + 40 + size]
        if not size:
            return b""
        if size > len(self.data):
            raise ValueError("Unsupported sparse control file size")
        result = bytearray()
        for logical, count, high, block in self.extents(inode + 40):
            # EXT4 marks lengths above 0x8000 as unwritten.
            if high or logical * BLOCK < len(result) or not 0 < count <= 0x8000:
                raise ValueError(
                    f"Unsupported control extent {nid=} {logical=} {count=}"
                )
            if (block + count) * BLOCK > len(self.data):
                raise ValueError("Truncated control extent")
            if logical * BLOCK >= size:
                raise ValueError("Control extent starts beyond file size")
            result.extend(bytes(logical * BLOCK - len(result)))
            result.extend(self.data[block * BLOCK : (block + count) * BLOCK])
        # A final sparse hole has no following extent. The Lenovo Wi-Fi HAL
        # ends with eight such bytes. Bound expansion to the input image.
        return bytes(result[:size]).ljust(size, b"\0")

    def directory(self, nid: int) -> dict[str, int]:
        data = self.read(nid)
        entries = {}
        offset = 0
        while offset < len(data):
            child, length, size = struct.unpack_from("<IHB", data, offset)
            if length < 8 + size:
                raise ValueError("Invalid directory record")
            if child:
                entries[data[offset + 8 : offset + 8 + size].decode()] = child
            offset += length
        return entries


class Erofs:
    def __init__(self, data: mmap.mmap | bytes) -> None:
        self.data = data
        if u32(data, 1024) != 0xE0F5E1E2 or data[1036] != 12:
            raise ValueError("Expected C.09 EROFS")
        self.root = u16(data, 1038)
        self.base = u32(data, 1064) * BLOCK

    def read(self, nid: int) -> bytes:
        start = self.base + nid * 32
        fmt, attrs = struct.unpack_from("<HH", self.data, start)
        size = u32(self.data, start + 8)
        block = u32(self.data, start + 16)
        end = start + (64 if fmt & 1 else 32) + (8 + attrs * 4 if attrs else 0)
        layout = fmt >> 1
        if layout == 0:
            return self.data[block * BLOCK : block * BLOCK + size]
        if layout == 2:
            tail = size % BLOCK
            return (
                self.data[block * BLOCK : block * BLOCK + size - tail]
                + self.data[end : end + tail]
            )
        header = (end + 7) & ~7
        if layout != 3 or self.data[header + 6 : header + 8] != b"\0\0":
            raise ValueError(f"Unsupported compression at {nid}")
        return self.decompress(header, size, block)

    def decompress(self, header: int, size: int, blocks: int) -> bytes:
        # EROFS compact indexes pack two 16-bit entries or sixteen 14-bit
        # entries with a trailing physical block address per pack.
        flags = u16(self.data, header + 4)
        offset = header + 8
        count = (size + BLOCK - 1) // BLOCK
        prefix = ((-offset) % 32) // 4
        heads = []
        physical = None
        stop = 0
        for index in range(count):
            if index == stop:
                compact = (
                    flags & 1 and prefix <= index < prefix + (count - prefix) // 16 * 16
                )
                length, bits = (16, 14) if compact else (2, 16)
                stop = index + length
                end = offset + (32 if compact else 8)
                pack = int.from_bytes(self.data[offset : end - 4], "little")
                offset = end
                if physical is None:
                    physical = u32(self.data, offset - 4) + (0 if flags & 2 else 1)
            entry = pack & 0x3FFF
            pack >>= bits
            kind = entry >> 12
            if kind == 2:
                if entry & 0x800 and flags & 2:
                    heads[-1][2] = entry & 0x7FF
                continue
            heads.append([index * BLOCK + (entry & 0xFFF), kind, 1])
        if heads and heads[-1][0] == size:
            heads.pop()
        if not heads or heads[0][0] or sum(h[2] for h in heads) != blocks:
            raise ValueError(
                f"Invalid cluster map at {header}, {blocks=}, {heads[:10]}"
            )
        result = bytearray()
        library = (
            ctypes.util.find_library("lz4") or "/opt/homebrew/opt/lz4/lib/liblz4.dylib"
        )
        lz4 = ctypes.CDLL(library)
        for i, (start, kind, span) in enumerate(heads):
            end = heads[i + 1][0] if i + 1 < len(heads) else size
            raw = self.data[physical * BLOCK : (physical + span) * BLOCK]
            physical += span
            width = end - start
            if width <= 0 or kind not in (0, 1) or len(raw) != span * BLOCK:
                raise ValueError(f"Unsupported cluster at {header}")
            if kind == 0:
                result.extend(raw[:width])
                continue
            raw = raw.lstrip(b"\0")
            buffer = ctypes.create_string_buffer(width)
            got = lz4.LZ4_decompress_safe_partial(raw, buffer, len(raw), width, width)
            if got != width:
                raise ValueError(
                    f"Invalid LZ4 at {header}, {start=}, {width=}, {got=}, {span=}"
                )
            result.extend(buffer.raw)
        if len(result) != size:
            raise ValueError("Truncated EROFS file")
        return bytes(result)

    def directory(self, nid: int) -> dict[str, int]:
        data = self.read(nid)
        entries = {}
        for offset in range(0, len(data), BLOCK):
            chunk = data[offset : offset + BLOCK]
            limit = u16(chunk, 8)
            for pos in range(0, limit, 12):
                start = u16(chunk, pos + 8)
                end = u16(chunk, pos + 20) if pos + 12 < limit else len(chunk)
                name = chunk[start:end].split(b"\0")[0].decode()
                entries[name] = u32(chunk, pos)
        return entries


def open_image(path: Path) -> Ext4 | Erofs:
    with path.open("rb") as source:
        data = mmap.mmap(source.fileno(), 0, access=mmap.ACCESS_READ)
    return Erofs(data) if u32(data, 1024) == 0xE0F5E1E2 else Ext4(data)
