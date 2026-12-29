"""Rebuild the four signed Media32 upgrade images from matching Media28 files."""

import argparse
import hashlib
import os
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMAGES = ("product.img", "system_ext.img", "system.img", "vbmeta_system.img")
PATCH = "Media28-to-Media32.zip"


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def manifest(path: Path) -> dict[str, str]:
    entries = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        expected, filename = line.split()
        name = filename.removeprefix("*").removeprefix("./")
        if (
            name in entries
            or len(bytes.fromhex(expected)) != hashlib.sha256().digest_size
        ):
            raise ValueError(f"Invalid entry for {name} in {path.name}")
        entries[name] = expected
    return entries


def check_images(folder: Path, hashes: dict[str, str]) -> None:
    for name in IMAGES:
        image = folder / name
        if name not in hashes or not image.is_file() or digest(image) != hashes[name]:
            raise ValueError(f"Missing or mismatched image: {image}")
        print(f"Verified {name}", flush=True)


def apply_changes(base: Path, dest: Path, patch: zipfile.ZipFile) -> None:
    """Apply named byte ranges only to new copies. Never extract arbitrary paths."""
    groups = {name: [] for name in IMAGES}
    for item in patch.infolist():
        name, offset = item.filename.split("/")
        if name not in groups or not offset.isdecimal() or not item.file_size:
            raise ValueError(f"Unexpected patch entry: {item.filename}")
        groups[name].append((int(offset), item))
    for name, ranges in groups.items():
        if not ranges:
            raise ValueError(f"No changes for {name}")
        target = dest / name
        shutil.copyfile(base / name, target)
        size = target.stat().st_size
        with target.open("r+b") as output:
            end = 0
            for start, item in ranges:
                if start < end or start + item.file_size > size:
                    raise ValueError(f"Invalid patch range for {name}")
                output.seek(start)
                with patch.open(item) as data:
                    shutil.copyfileobj(data, output)
                end = start + item.file_size
                if output.tell() != end:
                    raise ValueError(f"Short patch for {name}")


def rebuild(base: Path, patch: Path, output: Path | None, manifests: Path) -> None:
    if output is not None and os.path.lexists(output):
        raise FileExistsError(f"Choose a new output folder: {output}")
    if digest(patch) != manifest(manifests / "patch.sha256").get(PATCH):
        raise ValueError("Wrong or incomplete Media32 patch")
    check_images(base, manifest(manifests / "Media28.sha256"))
    if output is None:
        return
    needed = sum((base / name).stat().st_size for name in IMAGES)
    if shutil.disk_usage(output.parent).free < needed:
        raise OSError(f"Need {needed:,} free bytes on the output volume")
    # Reserve the new directory exclusively. Keep incomplete files out of its root.
    output.mkdir()
    try:
        with tempfile.TemporaryDirectory(dir=output) as work:
            stage = Path(work)
            with zipfile.ZipFile(patch) as archive:
                apply_changes(base, stage, archive)
            check_images(stage, manifest(manifests / "SHA256SUMS"))
            for name in IMAGES:
                (stage / name).rename(output / name)
    except (OSError, ValueError, zipfile.BadZipFile, KeyboardInterrupt):
        if not any(output.iterdir()):
            output.rmdir()
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path, help="Media28 backup directory")
    parser.add_argument("--patch", type=Path, default=ROOT / PATCH)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--output", type=Path, help="new directory on a large-file filesystem"
    )
    mode.add_argument(
        "--check-only", action="store_true", help="verify patch and inputs only"
    )
    args = parser.parse_args()
    try:
        rebuild(args.base, args.patch, args.output, ROOT / "manifests")
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        sys.exit(f"Build stopped: {error}")
    print(
        "Inputs verified."
        if args.check_only
        else "Four Media32 images verified. No device changes made."
    )


if __name__ == "__main__":
    main()
