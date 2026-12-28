"""Stage unsigned TB-9707F boot and recovery payloads from pinned local inputs."""

import argparse
import dataclasses
import gzip
import hashlib
import pathlib
import struct
import zlib

if __package__:
    from scripts import ramdisk_fstab
else:
    import ramdisk_fstab

ROOT = pathlib.Path(__file__).resolve().parents[1] / "out"
# SHA-256 of the 2026-12-20 Lineage control extractions and reviewed conversion.
PINS = {
    "boot": "a0d4114a0d31061c05f7bc0b64c66dc42448e9b60abd524a51dbb244f54ea16b",
    "recovery": "276f82b1abd0dc57b50a68b2ca391c6413e1d8dddb0b4f0d8bf879bf9b146ff0",
}
# tools/boot-probe.c from the tested Debian arm64 static build and newc archive.
PROBE_PIN = "b895d250e3fdf04f11b2286f73435a517cdf786ddc805ab9c63c6e58b805480d"
FSTAB_PIN = "a34c4f01637e5903fc85fe22e968fc4378341ade97c1c3e751a8385f4163e456"
PATHS = {"boot": b"system/etc/fstab.qcom", "recovery": b"system/etc/recovery.fstab"}

# Android boot_img_hdr_v2 offsets and measured page size of both controls.
PAGE = 4096
SIZE_FIELDS = (8, 16, 24, 1632, 1648)
DTBO_OFFSET = 1636
IMAGE_ID = slice(576, 596)


def _pinned(path: pathlib.Path, digest: str) -> bytes:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"SHA-256 mismatch: {path}")
    return data


@dataclasses.dataclass(frozen=True)
class Entry:
    """Offsets into a newc record including its original padding."""

    name: bytes
    start: int
    data: int
    end: int
    stop: int


def _entries(raw: bytes) -> list[Entry]:
    """Walk newc's 110-byte headers, four-byte alignment and final zero fill."""
    entries = []
    pos = 0
    while raw[pos : pos + 6] == b"070701":
        size = int(raw[pos + 54 : pos + 62], 16)
        length = int(raw[pos + 94 : pos + 102], 16)
        name = raw[pos + 110 : pos + 110 + length]
        data = (pos + 110 + length + 3) & ~3
        end = data + size
        stop = (end + 3) & ~3
        if not name.endswith(b"\0") or stop > len(raw):
            raise ValueError("Malformed newc entry")
        entries.append(Entry(name[:-1], pos, data, end, stop))
        if name == b"TRAILER!!!\0":
            if size or any(raw[stop:]):
                raise ValueError("Invalid cpio trailer or padding")
            return entries
        pos = stop
    raise ValueError("Missing newc header or trailer")


def _replace(raw: bytes, target: bytes, table: bytes) -> bytes:
    """Splice one regular root-owned file without extracting to the host."""
    (entry,) = [e for e in _entries(raw) if e.name == target]
    attrs = struct.unpack("8s8s8s8s", raw[entry.start + 14 : entry.start + 46])
    if tuple(int(field, 16) for field in attrs) != (0o100644, 0, 0, 1):
        raise ValueError("Unexpected fstab mode, owner or link count")
    if ramdisk_fstab.generate(raw[entry.data : entry.end]) != table:
        raise ValueError("Candidate differs from converted ramdisk fstab")
    size = entry.start + 54
    updated = (
        raw[:size]
        + b"%08x" % len(table)
        + raw[size + 8 : entry.data]
        + table
        + bytes(-len(table) % 4)
        + raw[entry.stop :]
    )
    # Keep the exact control archive length, including its zero-filled tail.
    return updated + bytes(len(raw) - len(updated))


def verify_archive(before: bytes, after: bytes, target: bytes, table: bytes) -> int:
    """Compare complete records, exempting only target size, data and data pad."""
    if len(before) != len(after):
        raise ValueError("Changed cpio length")
    found = 0
    original = _entries(before)
    for old, new in zip(original, _entries(after), strict=True):
        if old.name != target:
            if before[old.start : old.stop] != after[new.start : new.stop]:
                raise ValueError(f"Unexpected change to {old.name!r}")
            continue
        found += 1
        if (
            before[old.start : old.start + 54] != after[new.start : new.start + 54]
            or before[old.start + 62 : old.data] != after[new.start + 62 : new.data]
            or after[new.data : new.end] != table
            or any(after[new.end : new.stop])
        ):
            raise ValueError("Unexpected fstab metadata or contents")
    if found != 1:
        raise ValueError("Expected one matching fstab")
    return len(original) - 1  # Exclude TRAILER!!!.


def _sections(image: bytes) -> list[bytes]:
    """Validate v2 layout, including mkbootimg's legacy component ID."""
    if (
        image[:8] != b"ANDROID!"
        or struct.unpack_from("<II", image, 36) != (PAGE, 2)
        or struct.unpack_from("<I", image, 1644)[0] != 1660
    ):
        raise ValueError("Expected control boot header v2")
    digest = hashlib.sha1(usedforsecurity=False)
    parts = []
    pos = PAGE
    for offset in SIZE_FIELDS:
        size = struct.unpack_from("<I", image, offset)[0]
        if offset == 1632 and struct.unpack_from("<Q", image, DTBO_OFFSET)[0] != (
            pos if size else 0
        ):
            raise ValueError("Incorrect recovery DTBO offset")
        end = pos + size
        parts.append(image[pos:end])
        digest.update(parts[-1])
        digest.update(image[offset : offset + 4])
        pos = end + (-end % PAGE)
        if any(image[end:pos]):
            raise ValueError("Unexpected component padding")
    if pos != len(image) or image[IMAGE_ID] != digest.digest():
        raise ValueError("Incorrect boot payload length or ID")
    return parts


def _assemble(control: bytes, target: bytes, table: bytes) -> tuple[bytes, int]:
    """Build a new v2 payload ending before any signing data."""
    end, vbmeta = struct.unpack_from(">QQ", control, len(control) - 52)
    if (
        control[-64:-60] != b"AVBf"
        or end != vbmeta
        or control[end : end + 4] != b"AVB0"
    ):
        raise ValueError("Unexpected control AVB boundaries")
    parts = _sections(control[:end])
    original = gzip.decompress(parts[1])
    # zlib's gzip wrapper uses a zero timestamp and default compression.
    parts[1] = zlib.compress(_replace(original, target, table), wbits=31)
    result = _repack_v2(control, parts)
    actual = _sections(result)
    count = verify_archive(original, gzip.decompress(actual[1]), target, table)
    return result, count


def _repack_v2(control: bytes, parts: list[bytes]) -> bytes:
    header = bytearray(control[:PAGE])
    struct.pack_into("<I", header, 16, len(parts[1]))
    digest = hashlib.sha1(usedforsecurity=False)
    payload = bytearray()
    for index, part in enumerate(parts):
        if index == 3 and part:
            struct.pack_into("<Q", header, DTBO_OFFSET, PAGE + len(payload))
        digest.update(part)
        digest.update(struct.pack("<I", len(part)))
        payload.extend(part)
        payload.extend(bytes(-len(part) % PAGE))
    header[IMAGE_ID] = digest.digest()
    result = bytes(header) + payload
    actual = _sections(result)
    if actual[0] != parts[0] or actual[2:] != parts[2:]:
        raise ValueError("Changed non-ramdisk component")
    return result


def boot_probe(archive: bytes) -> bytes:
    """Accept only the RAM probe tested under QEMU, with the pinned tablet kernel."""
    if hashlib.sha256(archive).hexdigest() != PROBE_PIN:
        raise ValueError("Unverified probe archive")
    control = _pinned(ROOT / "control" / "boot.img", PINS["boot"])
    payload_size = struct.unpack_from(">Q", control, len(control) - 52)[0]
    parts = _sections(control[:payload_size])
    parts[1] = archive
    return _repack_v2(control, parts)


def stage() -> None:
    """Preflight both pinned images before creating either exclusive output."""
    directory = ROOT / "ramdisk"
    if directory.is_symlink() or ROOT.is_symlink():
        raise ValueError("Refusing redirected output directory")
    table = _pinned(directory / "fstab.qcom", FSTAB_PIN)
    pending = {}
    for kind, pin in PINS.items():
        path = directory / f"{kind}.img.unsigned"
        if path.exists() or path.is_symlink():
            raise FileExistsError(path)
        control = _pinned(ROOT / "control" / f"{kind}.img", pin)
        pending[path] = _assemble(control, PATHS[kind], table)
    for path, (image, count) in pending.items():
        with path.open("xb") as output:
            output.write(image)
        if path.read_bytes() != image:
            raise ValueError(f"Readback mismatch: {path}")
        print(
            path.name, len(image), hashlib.sha256(image).hexdigest(), count, "entries"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        stage()
    except (OSError, ValueError, struct.error, zlib.error) as error:
        parser.error(str(error))
