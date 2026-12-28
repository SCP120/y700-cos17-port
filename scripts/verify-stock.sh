#!/bin/sh
# Compare an extracted stock ZUI set to the currently booted TB-9707F over USB.
set -eu
src=${1:?Provide a directory of extracted, unsuffixed stock Android images}
test "$(adb -d shell getprop ro.product.device)" = TB-9707F
test "$(adb -d shell getprop ro.boot.vbmeta.hash_alg)" = sha256
device=$(adb -d shell getprop ro.boot.vbmeta.digest)
test -n "$device"
for partition in vbmeta vbmeta_system system system_ext product vendor odm boot dtbo recovery; do
    if [ ! -s "$src/$partition.img" ]; then
        echo "Missing $partition.img" >&2
        exit 1
    fi
done
actual=$(python3 out/bin/avbtool.py calculate_vbmeta_digest --image "$src/vbmeta.img" --hash_algorithm sha256)
if [ "$actual" != "$device" ]; then
    echo 'Rejected archive. The running device reports a different vbmeta digest.' >&2
    exit 1
fi
python3 out/bin/avbtool.py verify_image --image "$src/vbmeta.img" --follow_chain_partitions
echo 'Android image verification passed. This check covers Android images only.'
