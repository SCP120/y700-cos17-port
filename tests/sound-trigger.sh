#!/bin/bash
set -euo pipefail
export LC_ALL=C
source_jar=${1:?Original services.jar}
tools=${2:?Android build-tools directory}
output=${3:?New aligned JAR}
work=$(mktemp -d)
trap 'rm -f "$work"/{unaligned.jar,classes3.dex,dump,wrong.jar}; rmdir "$work"' EXIT
if python3 scripts/sound-trigger.py /dev/null "$work/wrong.jar" 2>/dev/null; then exit 1; fi
test ! -e "$work/wrong.jar"
donor=${4-C09}
other=EX01-C01
if [[ $donor == EX01-C01 ]]; then other=C09; fi
if python3 scripts/sound-trigger.py "$source_jar" "$work/wrong.jar" "$other" 2>/dev/null; then exit 1; fi
test ! -e "$work/wrong.jar"
python3 scripts/sound-trigger.py "$source_jar" "$work/unaligned.jar" "$donor"
"$tools/zipalign" 4 "$work/unaligned.jar" "$output"
"$tools/zipalign" -c 4 "$output"
unzip -tq "$output"
python3 - "$source_jar" "$output" <<'PY'
import sys
import zipfile
with zipfile.ZipFile(sys.argv[1]) as before, zipfile.ZipFile(sys.argv[2]) as after:
    assert before.namelist() == after.namelist()
    for name in before.namelist():
        if name != "classes3.dex":
            assert before.read(name) == after.read(name)
    old, new = before.read("classes3.dex"), after.read("classes3.dex")
    assert len(old) == len(new)
    # DEX header bytes 8..31 are the checksum and SHA-1, recomputed by the writer.
    assert old[:8] == new[:8]
    assert [(a, b) for a, b in zip(old[32:], new[32:]) if a != b] == [(7, 8), (40, 39), (222, 0)]
PY
unzip -p "$output" classes3.dex > "$work/classes3.dex"
"$tools/dexdump" -c "$work/classes3.dex"
"$tools/dexdump" -d "$work/classes3.dex" | awk '/SoundTriggerModule.attachToHal:\(\)V$/{on=1}on{print} /004d: iget-object/ {on=0}' > "$work/dump"
grep -F '0045: goto 004d' "$work/dump"
grep -F '004c: throw v0' "$work/dump"
grep -F '004d: iget-object' "$work/dump" | grep -F 'mHalService'
