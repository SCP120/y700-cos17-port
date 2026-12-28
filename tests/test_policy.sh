#!/bin/bash
# Run in the same isolated Linux container as the probe.
set -euo pipefail
cd /work
sha256sum -c inputs.sha256
cmp control/reference.bin control/policy.bin
# Measured on the raw TB-9707F mix. EX01 adds four ashmem conflicts.
case ${1-C09} in
    C09) conflicts=9 ;;
    EX01-C01) conflicts=13 ;;
    *) exit 1 ;;
esac
test "$(grep -c '^neverallow check failed' oppo/compile.log)" = "$conflicts"
test ! -s oppo/policy.bin
test -s strict/policy.bin
python3 - "${1-C09}" <<'PY'
import difflib
from pathlib import Path
import sys

raw = Path("oppo/inputs.list").read_text().splitlines()
strict = Path("strict/inputs.list").read_text().splitlines()
assert len(raw) == 10 and raw[-1] == "control/odm_sepolicy.cil"
assert strict == [s.replace("control/vendor_", "strict/vendor_") for s in raw]
for path in strict:
    assert "(typepermissive " not in Path(path).read_text()
before = Path("control/vendor_sepolicy.cil").read_text().splitlines()
after = Path("strict/vendor_sepolicy.cil").read_text().splitlines()
changes = list(difflib.unified_diff(before, after, n=0))
removed = [line for line in changes[2:] if line.startswith("-")]
assert not any(line.startswith("+") for line in changes[2:])
if sys.argv[1] == "EX01-C01":
    removed.remove("-(allow domain ashmem_libcutils_device_202604 (chr_file (open)))")
assert len(removed) == 23
assert sum(line.startswith("-(allow ") for line in removed) == 17
assert sum(line.startswith("-(typepermissive ") for line in removed) == 6
PY
