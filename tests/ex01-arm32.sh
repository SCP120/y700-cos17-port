#!/bin/bash
# All inputs are disposable local paths, with no physical devices or guest disks.
set -euo pipefail
root=${1:?Absolute path of the prepared guest root}
kernel=${2:?Absolute path of the pinned virtual kernel}
work=${3:?New absolute output directory}
mkdir "$work"
test -x "$root/init" && test -s "$root/linkerconfig/ld.config.txt"
(cd "$root" && find . -print | cpio -o -H newc > "$work/initramfs.cpio")
# Same 8 GiB memory and PL011 address as the prior TB-9707F virtual probe.
# The tested ranchu64 4.19.325 guest caps the virtual CPU count at four.
docker run --rm --network none --user 65534:65534 --cap-drop ALL --read-only \
    --security-opt no-new-privileges -v "$kernel:/kernel:ro" \
    -v "$work/initramfs.cpio:/ram:ro" y700-guest:local \
    qemu-system-aarch64 -machine virt,gic-version=3 -cpu cortex-a57 -m 8G -smp 4 \
    -nodefaults -display none -serial stdio -monitor none -nic none -no-reboot \
    -kernel /kernel -initrd /ram -append 'console=ttyAMA0 earlycon=pl011,0x09000000 panic=-1' \
    > "$work/guest.log" 2>&1
python3 -B - "$work/guest.log" <<'PY'
from pathlib import Path
import sys
# Frozen dependency listing counts including vDSO from the first EX01 virtual run.
counts = {
    "android.hardware.audio.service": 21,
    "android.hardware.cas@1.2-service": 22,
    "android.hardware.media.omx@1.0-service": 86,
    "vendor.qti.media.c2@1.0-service": 84,
}
log = Path(sys.argv[1]).read_text().splitlines()
if not any("Linux version 4.19.325-" in line for line in log):
    raise ValueError("Unexpected kernel")
for name, count in counts.items():
    path = "/vendor/bin/hw/" + name
    begin, end = "BEGIN " + path, "END 0 " + path
    if log.count(begin) != 1 or log.count(end) != 1:
        raise ValueError(f"Incomplete or failed listing for {path}")
    rows = log[log.index(begin) + 1:log.index(end)]
    providers = [row.split()[2] for row in rows if " => " in row]
    required = {"/apex/com.android.runtime/lib/bionic/libc.so", "/vendor/lib/libbinder.so"}
    if name == "android.hardware.media.omx@1.0-service":
        required.update({"/system/lib/libEGL.so", "/system/lib/libGLESv2.so", "/system/lib/libsync.so"})
    if len(providers) != count or not required.issubset(providers):
        raise ValueError(f"Unexpected ARM32 providers for {name}")
    print(name, count, "entries verified")
PY
