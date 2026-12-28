#!/bin/bash
# After avb-images.sh, bind the signed files to the reviewed EX01 and Lenovo inputs.
set -euo pipefail
cd /build

check_payload() {
    local name=$1 source=$2
    test -s "$source"
    cmp -n "$(stat -c %s "$source")" "$source" "$name.img"
    echo "Matched $name payload"
}

for part in boot recovery; do
    check_payload "$part" "/ramdisk/$part.img.unsigned"
    test "$(stat -c %s "$part.img")" = "$(stat -c %s "/control/$part.img")"
done
cmp dtbo.img /control/dtbo.img
check_payload vendor /hardware/vendor.ext4
check_payload odm /camera/odm.ext4
for part in product system_ext system; do
    check_payload "$part" "/port/$part.erofs"
done

# Match the TB-9707F development chain and rollback indices in assemble-avb.sh.
check_descriptors() {
    local image=$1 index=$2 expected=$3 info names
    info=$(avbtool info_image --image "$image.img")
    grep -Eq "^Rollback Index: +$index$" <<< "$info"
    names=$(awk '/Partition Name:/ {print $3}' <<< "$info" | LC_ALL=C sort | paste -sd ' ' -)
    if [[ "$names" != "$expected" ]]; then
        echo "Unexpected $image descriptors: $names" >&2
        return 1
    fi
    echo "Verified $image index $index and descriptors $names"
}
check_descriptors vbmeta 0 'boot dtbo odm recovery vbmeta_system vendor'
check_descriptors vbmeta_system 1793491200 'product system system_ext'
check_descriptors recovery 1 recovery
