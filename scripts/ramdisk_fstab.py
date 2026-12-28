"""Generate a separate TB-9707F EROFS fstab from the LineageOS 24 control."""

import argparse
import pathlib
import re

_TARGETS = {b"system", b"system_ext", b"product"}
_MANAGER = b"wait,slotselect,avb=vbmeta_system,logical,first_stage_mount"
_SYSTEM_KEYS = (
    b",avb_keys=/avb/q-gsi.avbpubkey:/avb/r-gsi.avbpubkey:/avb/s-gsi.avbpubkey"
)


def generate(source: bytes) -> bytes:
    """Convert exactly one control row per target, rejecting policy drift."""
    if b"\0" in source:
        raise ValueError("Expected a text fstab")
    lines = source.split(b"\n")
    seen = set()
    for index, line in enumerate(lines):
        fields = list(re.finditer(rb"\S+", line.partition(b"#")[0]))
        if not fields:
            continue
        if len(fields) != 5:
            raise ValueError(f"Expected five fields on line {index + 1}")
        device, mount, fs_type, options, manager = [f.group() for f in fields]
        if device not in _TARGETS and mount.strip(b"/") not in _TARGETS:
            continue
        if device not in _TARGETS or mount != b"/" + device or device in seen:
            raise ValueError(f"Unexpected or duplicate mount on line {index + 1}")
        expected = _MANAGER + (_SYSTEM_KEYS if device == b"system" else b"")
        if manager != expected:
            raise ValueError(f"Unexpected fs_mgr policy on line {index + 1}")
        if (fs_type, options) == (b"ext4", b"ro,barrier=1,discard"):
            lines[index] = (
                line[: fields[2].start()]
                + b"erofs"
                + line[fields[2].end() : fields[3].start()]
                + b"ro"
                + line[fields[3].end() :]
            )
        elif (fs_type, options) != (b"erofs", b"ro"):
            raise ValueError(f"Unexpected filesystem or options on line {index + 1}")
        seen.add(device)
    if seen != _TARGETS:
        raise ValueError(f"Missing mounts: {sorted(_TARGETS - seen)}")
    return b"\n".join(lines)


def main() -> None:
    """Validate before creating the output and refuse all overwrites."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=pathlib.Path)
    parser.add_argument("output", type=pathlib.Path)
    args = parser.parse_args()
    try:
        result = generate(args.source.read_bytes())
        with args.output.open("xb") as output:
            output.write(result)
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
