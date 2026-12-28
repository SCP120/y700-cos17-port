#!/bin/bash
# Compare two independently verified EX01 packs after fsck and checksum checks.
set -euo pipefail
first=${1:?Original output directory}
second=${2:?Fresh output directory}
for part in product system_ext system; do
    left="$first/$part.erofs"
    right="$second/$part.erofs"
    test ! "$left" -ef "$right"
    # EROFS superblock starts at 1024. Skip only its checksum and UUID fields.
    python3 - "$left" "$right" <<'PY'
from pathlib import Path
import sys

def header(path: str) -> bytes:
    with Path(path).open("rb") as stream:
        data = stream.read(1088)
    if len(data) != 1088 or data[1024:1028] != bytes.fromhex("e2e1f5e0"):
        raise ValueError(f"Invalid EROFS header in {path}")
    return data[:1028] + data[1032:1072]

if header(sys.argv[1]) != header(sys.argv[2]):
    raise ValueError(f"EROFS header changed in {sys.argv[2]}")
PY
    cmp "$left" "$right" 1088 1088
    echo "$part matched outside checksum and UUID"
done
