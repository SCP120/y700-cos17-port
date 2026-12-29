"""Compare a TB-9707F candidate against Media28 plus the reviewed offline delta."""

import argparse
import hashlib
import stat
import struct
import time
from pathlib import Path

from linker_images import BLOCK, Erofs, open_image, u16, u32

PARTS = ("product", "system_ext", "system")
MANIFEST = Path(__file__).resolve().parents[1] / "manifests/changes.tsv"


def changes() -> dict[str, tuple[str, str]]:
    data = MANIFEST.read_bytes()
    if (
        hashlib.sha256(data).hexdigest()
        != "a4e4b5ea837968b8be1eb51de79be52c1d062d62a7f25d6c4b251fa03ce62d1d"
    ):
        raise ValueError("Change list mismatch")
    rows = {}
    for line in data.decode().splitlines():
        path, old, new = line.split("\t")
        if path in rows or old == new or path.split("/")[0] not in PARTS:
            raise ValueError(f"Bad change row {path}")
        rows[path] = old, new
    return rows


def attributes(fs: Erofs, offset: int) -> tuple[bytes, ...]:
    """Expand shared entries so a fresh mkfs may reorder the xattr table."""
    data = fs.data
    count = u16(data, offset + 2)
    if not count:
        return ()
    # EROFS extended inode and xattr ibody header. Entry sizes are padded to four bytes.
    start = offset + 64
    end = start + 8 + 4 * count
    shared = data[start + 4]
    table = u32(data, 1068) * BLOCK
    entries = [data[start : start + 4]]
    pos = start + 12
    for _ in range(shared):
        pointer = table + 4 * u32(data, pos)
        length = 4 + data[pointer] + u16(data, pointer + 2)
        entries.append(data[pointer : pointer + length])
        pos += 4
    while pos < end:
        length = 4 + data[pos] + u16(data, pos + 2)
        entries.append(data[pos : pos + length])
        pos += (length + 3) & ~3
    if pos != end:
        raise ValueError("Invalid xattr list")
    return tuple(sorted(entries))


def directory(fs: Erofs, nid: int, parent: int) -> dict[str, tuple[int, int]]:
    data = fs.read(nid)
    result = {}
    for offset in range(0, len(data), BLOCK):
        block = data[offset : offset + BLOCK]
        limit = u16(block, 8)
        if limit % 12 or not 0 < limit < len(block):
            raise ValueError(f"Invalid directory geometry {nid}")
        for pos in range(0, limit, 12):
            target, start, kind, reserved = struct.unpack_from("<QHBB", block, pos)
            end = u16(block, pos + 20) if pos + 12 < limit else len(block)
            name = block[start:end].split(b"\0")[0].decode()
            if (
                not name
                or name in result
                or reserved
                or "/" in name
                or not limit <= start < end <= len(block)
            ):
                raise ValueError(f"Malformed directory entry {nid} {name}")
            result[name] = target, kind
    if result.pop(".", None) != (nid, 2) or result.pop("..", None) != (parent, 2):
        raise ValueError(f"Directory parent mismatch {nid}")
    return result


def inventory(image: Path, part: str) -> dict[str, tuple]:
    fs = open_image(image)
    if not isinstance(fs, Erofs):
        raise TypeError("Input must be EROFS")
    data = fs.data
    if u32(data, 1060) * BLOCK > len(data):
        raise ValueError("Truncated image")
    result = {}
    links = {}
    types = {1: stat.S_IFREG, 2: stat.S_IFDIR, 7: stat.S_IFLNK}
    prefix = "" if part == "system" else part

    def visit(path: str, nid: int, kind: int, parent: int) -> None:
        pos = fs.base + nid * 32
        fmt, _, mode, _, size = struct.unpack_from("<4HQ", data, pos)
        if fmt not in (1, 5, 7) or stat.S_IFMT(mode) != types.get(kind):
            raise ValueError(f"Unexpected inode format {path}")
        uid, gid, sec, nsec, nlink = struct.unpack_from("<IIQII", data, pos + 24)
        first = links.setdefault(nid, path)
        if kind == 2 and first != path:
            raise ValueError(f"Linked directory {path}")
        if kind == 2:
            for name, (child, child_kind) in sorted(directory(fs, nid, parent).items()):
                visit((path + "/" + name).lstrip("/"), child, child_kind, nid)
            payload = None
        else:
            content = fs.read(nid)
            if len(content) != size:
                raise ValueError(f"Length mismatch {path}")
            payload = hashlib.sha256(content).hexdigest()
        result[path] = (
            mode,
            uid,
            gid,
            sec,
            nsec,
            nlink,
            first,
            attributes(fs, pos),
            payload,
        )

    visit(prefix, fs.root, 2, fs.root)
    if len(links) != struct.unpack_from("<Q", data, 1040)[0]:
        raise ValueError(f"Unreachable inodes {image.name}")
    fs.data.close()
    return result


def verify(base: Path, part: str, rows: dict, candidate: Path | None) -> None:
    start = time.monotonic()
    name = part + ".img"
    expected = inventory(base / name, part)
    count = 0
    for path, (old, new) in rows.items():
        if not path.startswith(part + "/"):
            continue
        if (
            path not in expected
            or not stat.S_ISREG(expected[path][0])
            or expected[path][-1] != old
        ):
            raise ValueError(f"Wrong base file {path}")
        expected[path] = (*expected[path][:-1], new)
        count += 1
    if not count:
        raise ValueError("Missing delta")
    if candidate:
        actual = inventory(candidate / name, part)
        if actual.keys() != expected.keys():
            raise ValueError(
                f"Path differences {sorted(actual.keys() ^ expected.keys())[:10]}"
            )
        for path, record in expected.items():
            if record != actual[path]:
                raise ValueError(
                    f"{part} {path} expected={record} actual={actual[path]}"
                )
    action = "verified" if candidate else "base preflight"
    print(
        f"{action} {part}: {len(expected)} paths including root, {count} delta files, {time.monotonic() - start:.1f}s",
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("base", type=Path)
    parser.add_argument("--part", choices=PARTS)
    parser.add_argument("--candidate", type=Path, help="omit for base preflight")
    args = parser.parse_args()
    rows = changes()
    for part in [args.part] if args.part else PARTS:
        verify(args.base, part, rows, args.candidate)
