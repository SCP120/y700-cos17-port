#!/bin/bash
# Exercise the exact stock TB-9707F slot A geometry in a disposable container.
# Device size, metadata size, slot count and group ceilings come from ZUI 14
# lpdump. Slot B has no allocated logical extents on the measured device.
set -euo pipefail
cd "$(mktemp -d)"
parts=(system system_ext product vendor odm)
args=(--device-size 8589934592 --metadata-size 65536 --metadata-slots 3 --virtual-ab)
for slot in a b; do
    group=qti_dynamic_partitions_$slot
    args+=(--group "$group:8585740288")
    for part in "${parts[@]}"; do
        size=0
        if [[ $slot == a ]]; then
            size=$(stat -Lc %s "/images/$part.img")
            test "$size" -gt 0
            args+=(--image "${part}_a=/images/$part.img")
        fi
        args+=(--partition "${part}_$slot:readonly:$size:$group")
    done
done
lpmake "${args[@]}" --output super.img
test "$(stat -c %s super.img)" = 8589934592
mkdir readback
lpunpack super.img readback
for part in "${parts[@]}"; do
    cmp "readback/${part}_a.img" "/images/$part.img"
    test ! -s "readback/${part}_b.img"
    echo "Verified ${part}_a"
done
