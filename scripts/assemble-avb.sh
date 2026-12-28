#!/bin/bash
# Offline development signing only. /build is a fresh disposable output directory.
set -euo pipefail
cd /build
test -z "$(ls -A .)"
(cd /port && sha256sum -c SHA256SUMS)
echo 'a21ebfc01bdde61b0d704331f9915306c353e32ab7458aaad7f2c19ee81feb1d  /control/dtbo.img' | sha256sum -c -
# The pinned control uses RSA4096, SHA256, recovery location 2 and system location 1.
sign=(--key /keys/dev.pem --algorithm SHA256_RSA4096)
avbtool extract_public_key --key /keys/dev.pem --output development.avbpubkey
cp /control/dtbo.img dtbo.img
for part in boot recovery; do
    cp "/ramdisk/$part.img.unsigned" "$part.img"
    extra=()
    if [[ $part = recovery ]]; then
        extra=("${sign[@]}" --rollback_index 1)
    fi
    # Sizes of the control files match the physical fastboot partition-size responses.
    avbtool add_hash_footer --image "$part.img" --partition_name "$part" \
        --partition_size "$(stat -c %s "/control/$part.img")" --hash_algorithm sha256 "${extra[@]}"
done
for part in odm vendor product system_ext system; do
    case "$part" in
        odm|vendor) cp "/hardware/$part.ext4" "$part.img" ;;
        *) cp "/port/$part.erofs" "$part.img" ;;
    esac
    avbtool add_hashtree_footer --partition_name "$part" --hash_algorithm sha256 --image "$part.img"
    stat -c '%n %s' "$part.img"
done
# Use the measured rollback index of the Android 17 control, never a downgrade override.
avbtool make_vbmeta_image "${sign[@]}" --output vbmeta_system.img --rollback_index 1793491200 \
    --include_descriptors_from_image system.img --include_descriptors_from_image system_ext.img \
    --include_descriptors_from_image product.img
avbtool make_vbmeta_image "${sign[@]}" --output vbmeta.img \
    --chain_partition vbmeta_system:1:development.avbpubkey --chain_partition recovery:2:development.avbpubkey \
    --include_descriptors_from_image boot.img --include_descriptors_from_image dtbo.img \
    --include_descriptors_from_image vendor.img --include_descriptors_from_image odm.img
avbtool verify_image --image vbmeta.img --key /keys/public.pem --follow_chain_partitions \
    --expected_chain_partition vbmeta_system:1:development.avbpubkey \
    --expected_chain_partition recovery:2:development.avbpubkey
sha256sum ./*.img > SHA256SUMS
