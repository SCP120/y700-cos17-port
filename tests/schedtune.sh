#!/bin/bash
# Use donor and control system images. EX01 also needs its filtered init.rc.
set -euo pipefail
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/init/hw"
for file in cgroups.json task_profiles.json init/hw/init.rc; do
    dump.erofs --cat --path="/system/etc/$file" "$1" > "$work/$file"
done
if [[ ${3-C09} == EX01-C01 ]]; then
    if python3 /scripts/schedtune.py "$work" "$2" EX01-C01 2>"$work/error"; then exit 1; fi
    grep -F 'ValueError: Unexpected scheduler input' "$work/error"
    cp "${4:?Filtered EX01 init.rc required}" "$work/init/hw/init.rc"
fi
python3 /scripts/schedtune.py "$work" "$2" "${3-C09}"
grep -F 'mkdir /dev/stune/top-app' "$work/init/hw/init.rc"
grep -F 'chmod 0664 /dev/stune/top-app/tasks' "$work/init/hw/init.rc"
python3 - "$work" <<'PY'
import json
from pathlib import Path
import sys

root = Path(sys.argv[1])
groups = json.loads((root / "cgroups.json").read_text())["Cgroups"]
assert [g["Path"] for g in groups if g["Controller"] == "schedtune"] == ["/dev/stune"]
profiles = json.loads((root / "task_profiles.json").read_text())["Profiles"]
top = next(p for p in profiles if p["Name"] == "MaxPerformance")
assert [(a["Params"]["Controller"], a["Params"]["Path"]) for a in top["Actions"]] == [
    ("cpu", "top-app"), ("schedtune", "top-app")]
PY
if python3 /scripts/schedtune.py "$work" "$2" "${3-C09}" 2>"$work/error"; then exit 1; fi
grep -F 'ValueError: Unexpected scheduler input' "$work/error"
