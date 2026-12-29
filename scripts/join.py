"""Check all Media32 volumes and the combined ZIP before creating an archive."""

import argparse
import hashlib
import shutil
from pathlib import Path

MANIFESTS = Path(__file__).resolve().parents[1] / "manifests"


def assemble(folder: Path, manifests: Path, *, check_only: bool) -> Path:
    expected, name = (manifests / "ARCHIVE.sha256").read_text().split()
    rows = (manifests / "PARTS.sha256").read_text().splitlines()
    archive = folder / name
    combined = hashlib.sha256()
    parts = []
    for index, row in enumerate(rows, start=1):
        digest, filename = row.split()
        if filename != f"{name}.{index:03d}":
            raise ValueError("Unexpected part order")
        part = folder / filename
        current = hashlib.sha256()
        with part.open("rb") as source:
            while block := source.read(shutil.COPY_BUFSIZE):
                current.update(block)
                combined.update(block)
        if current.hexdigest() != digest:
            raise ValueError(f"Checksum mismatch for {filename}")
        parts.append(part)
    if not parts or combined.hexdigest() != expected:
        raise ValueError("Combined archive mismatch")
    if not check_only:
        with archive.open("xb") as output:
            for part in parts:
                with part.open("rb") as source:
                    shutil.copyfileobj(source, output)
        with archive.open("rb") as result:
            if hashlib.file_digest(result, "sha256").hexdigest() != expected:
                raise ValueError("Written archive failed verification")
    return archive


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    target = assemble(args.folder, MANIFESTS, check_only=args.check_only)
    print("Parts verified" if args.check_only else f"Archive verified {target}")
