"""Reconstruct unsigned Media32 EROFS filesystems on APFS from pinned private inputs."""

import argparse
import ctypes
import hashlib
import os
import struct
import zipfile
from pathlib import Path

from linker_images import open_image, u16, u32

if not __debug__:
    raise RuntimeError("Run with assertions enabled")
parser = argparse.ArgumentParser(description=__doc__)
for arg in ("media28", "delta", "donor", "output"):
    parser.add_argument(arg, type=Path)
args = parser.parse_args()
archive = args.delta
base = args.media28
if (
    hashlib.sha256(args.donor.read_bytes()).hexdigest()
    != "c789723a9cab356829a1ef8757f79bb19c70a1f51e40c93baedd6f6c76be35f3"
):
    raise ValueError("Wrong donor image")
for line in (
    (Path(__file__).resolve().parents[1] / "manifests/Media28.sha256")
    .read_text()
    .splitlines()
):
    digest, name = line.split()
    with (base / name.lstrip("*")).open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
            raise ValueError(f"Media28 mismatch {name}")
args.output.mkdir()
assert (
    hashlib.sha256(archive.read_bytes()).hexdigest()
    == "1b0f7bae442a38e74d15feca0134412217b68cb3f36ee39cb8a2be7b582d7223"
)
z = zipfile.ZipFile(archive)


def locate(s, path):
    n = s.root
    for name in path.split("/"):
        n = s.directory(n)[name]
    return n


def geometry(s, n):
    o = n * 32
    assert s.base == 0 and u16(s.data, o) & 1
    layout = u16(s.data, o) >> 1
    x = u16(s.data, o + 2)
    data = o + 64 + (8 + 4 * x if x else 0)
    length = u32(s.data, o + 8)
    b = u32(s.data, o + 16)
    if layout == 3:
        h = (data + 7) & ~7
        assert u16(s.data, h + 4) in (0, 1)
        return layout, data - o, length, u32(s.data, h + 12) + 1, b
    assert layout in (0, 2)
    return layout, data - o, length, b, (length + (4095 if layout == 0 else 0)) // 4096


def entries(part, s):
    for row in z.read("before-after.tsv").decode().splitlines():
        p, a, b = row.split("\t")
        if not p.startswith(part + "/"):
            continue
        path = p if part == "system" else p.split("/", 1)[1]
        n = locate(s, path)
        assert hashlib.sha256(s.read(n)).hexdigest() == a
        value = z.read(p)
        assert hashlib.sha256(value).hexdigest() == b
        yield path, n, value


donor = open_image(args.donor)


def allocate(pool, count):
    size, start = min((size, start) for start, size in pool.items() if size >= count)
    del pool[start]
    if size > count:
        pool[start + count] = size - count
    return start


for part in ["product", "system_ext", "system"]:
    s = open_image(base / (part + ".img"))
    pool = {}
    tasks = []
    for path, n, value in entries(part, s):
        d = locate(donor, path if part == "system" else part + "/" + path)
        l, x, length, b, count = geometry(s, n)
        L, X, Z, B, C = geometry(donor, d)
        assert (X, x) == (80, 80) and donor.read(d) == value
        if count:
            assert b not in pool
            pool[b] = count
        tasks.append((C, path, n, d))
    last = None
    for start in sorted(pool):
        if last is not None:
            assert start >= last + pool[last]
            if start == last + pool[last]:
                pool[last] += pool.pop(start)
                continue
        last = start

    writes = []
    free = dict(pool)
    for C, path, n, d in sorted(tasks, reverse=True):
        target = allocate(pool, C) if C else 0
        l, x, length, b, count = geometry(s, n)
        L, X, Z, B, C = geometry(donor, d)
        assert u32(s.data, n * 32 + 44) == 1
        if C:
            writes.append((target * 4096, donor.data[B * 4096 : (B + C) * 4096]))
        header = bytearray(s.data[n * 32 : n * 32 + x])
        struct.pack_into("<H", header, 0, 1 + 2 * L)
        struct.pack_into("<QI", header, 8, Z, C if L == 3 else target)
        if L == 3:
            # EROFS compact index begins 88 bytes from the inode. Two entries before 32-byte packs.
            header.extend(donor.data[d * 32 + 80 : d * 32 + 88])
            blocks = (Z + 4095) // 4096
            groups = max(0, (blocks - 2) // 16) if u16(header, 84) & 1 else 0
            tail = max(0, blocks - 2 - 16 * groups)
            for width in [8] + [32] * groups + [8] * ((tail + 1) // 2):
                start = d * 32 + len(header)
                v = u32(donor.data, start + width - 4)
                assert B - 1 <= v <= B + C
                header.extend(donor.data[start : start + width - 4])
                header.extend(struct.pack("<I", v + target - B))
        if L == 2:
            assert l == 2 and Z % 4096 <= length % 4096
            header.extend(donor.data[d * 32 + 80 : d * 32 + 80 + Z % 4096])
        offset = n * 32
        if Z > length:
            # Move enlarged inode and its index into released blocks. Keep mode, xattrs and link count.
            assert L == 3
            offset = allocate(pool, (len(header) + 4095) // 4096) * 4096
            folder, name = path.rsplit("/", 1)
            parent = locate(s, folder)
            pl, px, ps, pb, pc = geometry(s, parent)
            assert pl == 2
            directory = s.read(parent)
            matches = []
            for k in range(0, ps, 4096):
                pos = pb * 4096 + k if k < pc * 4096 else parent * 32 + px
                for j in range(0, u16(directory, k + 8), 12):
                    if struct.unpack_from("<Q", directory, k + j)[0] == n:
                        matches.append(pos + j)
            assert len(matches) == 1
            writes.append((matches[0], struct.pack("<Q", offset // 32)))
        writes.append((offset, header))
    dest = args.output / (part + ".img")
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.clonefile(os.fsencode(base / (part + ".img")), os.fsencode(dest), 0):
        raise OSError(ctypes.get_errno(), str(dest))
    assert dest.stat().st_nlink == 1
    with dest.open("r+b") as stream:
        stream.truncate(u32(s.data, 1060) * 4096)
        for k, blocks in free.items():
            stream.seek(k * 4096)
            stream.write(bytes(blocks * 4096))
        stop = 0
        for off, data in sorted(writes):
            assert stop <= off
            stop = off + len(data)
            stream.seek(off)
            stream.write(data)
    test = open_image(dest)
    for path, n, value in entries(part, s):
        assert test.read(locate(test, path)) == value, path
    print(part, "replacements verified", len(tasks))
