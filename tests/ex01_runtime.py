"""Compare packed EX01 runtime metadata to the K44 native service providers."""

import argparse
import struct
from pathlib import Path

from scripts.linker_images import BLOCK, Erofs, open_image, u16, u32


def metadata(fs: Erofs, path: str) -> tuple[int, int, int, bytes]:
    nid = fs.root
    for component in path.split("/"):
        nid = fs.directory(nid)[component]
    # K44 system_ext uses compact inodes. The new build uses extended inodes.
    start = fs.base + nid * 32
    extended = u16(fs.data, start) & 1
    if u16(fs.data, start + 2) != 2:
        raise ValueError(f"Unexpected inode or xattr layout for {path}")
    mode = u16(fs.data, start + 4)
    uid, gid = struct.unpack_from("<II" if extended else "<HH", fs.data, start + 24)
    header = start + (64 if extended else 32)
    if fs.data[header + 4] != 1:
        raise ValueError(f"Expected a single shared attribute for {path}")
    # EROFS superblock xattr_blkaddr and 4-byte shared entry offsets.
    entry = u32(fs.data, 1068) * BLOCK + u32(fs.data, header + 12) * 4
    size, namespace, length = struct.unpack_from("<BBH", fs.data, entry)
    value = entry + 4 + size
    if namespace != 6 or fs.data[entry + 4 : value] != b"selinux" or not length:
        raise ValueError(f"Missing SELinux label for {path}")
    return mode, uid, gid, fs.data[value : value + length]


def check(reference: Path, output: Path) -> None:
    manifest = (
        Path(__file__).resolve().parents[1] / "configs/tb9707f/EX01-C01/runtime.tsv"
    )
    pending = {line.split("\t")[0] for line in manifest.read_text().splitlines()}
    if not pending:
        raise ValueError("Empty runtime inventory")
    for part in ("system", "system_ext"):
        source = open_image(reference / f"{part}.img")
        packed = open_image(output / f"{part}.erofs")
        with source.data, packed.data:
            if not isinstance(source, Erofs) or not isinstance(packed, Erofs):
                raise TypeError(f"Expected EROFS for {part}")
            names = sorted(name for name in pending if name.startswith(part + "/"))
            for name in names:
                path = name if part == "system" else name.split("/", 1)[1]
                if metadata(source, path) != metadata(packed, path):
                    raise ValueError(f"Mode, owner or SELinux label changed for {name}")
                pending.remove(name)
            print(f"{part} verified {len(names)} runtime entries")
    if pending:
        raise ValueError(f"Unchecked paths {sorted(pending)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    check(args.reference, args.output)
