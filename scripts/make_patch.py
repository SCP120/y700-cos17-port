"""Create the offline kit's block patch from verified Media28 and Media32 images."""

import argparse
import zipfile
from pathlib import Path

from .local_build import IMAGES, PATCH, ROOT, check_images, digest, manifest

# Media28 and Media32 use 4096-byte EROFS blocks. Include the short vbmeta tail.
BLOCK = 4096


def make_patch(base: Path, target: Path, output: Path) -> None:
    with zipfile.ZipFile(output, "x") as archive:
        for name in IMAGES:
            with (base / name).open("rb") as old, (target / name).open("rb") as new:
                if (base / name).stat().st_size != (target / name).stat().st_size:
                    raise ValueError(f"Image size changed: {name}")
                while block := new.read(BLOCK):
                    if old.read(BLOCK) == block:
                        continue
                    start = new.tell() - len(block)
                    entry = zipfile.ZipInfo(f"{name}/{start}")
                    entry.compress_type = zipfile.ZIP_DEFLATED
                    with archive.open(entry, "w") as stream:
                        stream.write(block)
                        while block := new.read(BLOCK):
                            if old.read(BLOCK) == block:
                                break
                            stream.write(block)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    check_images(args.base, manifest(ROOT / "manifests/Media28.sha256"))
    check_images(args.target, manifest(ROOT / "manifests/SHA256SUMS"))
    make_patch(args.base, args.target, args.folder / PATCH)
    print(f"{digest(args.folder / PATCH)}  {PATCH}")
