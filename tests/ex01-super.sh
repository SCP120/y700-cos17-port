#!/bin/bash
# Disposable TB-9707F layout test. Mount only read-only inputs, no keys or devices.
set -euo pipefail
mkdir /images
cd /images
(cd /port && sha256sum -c SHA256SUMS)
used=0
for part in vendor odm product system_ext system; do
    case "$part" in
        vendor) source=/hardware/vendor.ext4 ;;
        odm) source=/camera/odm.ext4 ;;
        *) source=/port/$part.erofs ;;
    esac
    test -s "$source"
    image=$part.img
    cp "$source" "$image"
    # Same hashtree algorithm and default FEC as scripts/assemble-avb.sh.
    avbtool add_hashtree_footer --partition_name "$part" --hash_algorithm sha256 --image "$image"
    avbtool verify_image --image "$image"
    cmp -n "$(stat -c %s "$source")" "$source" "$image"
    size=$(stat -c %s "$image")
    echo "$part bytes with footer $size"
    used=$((used + size))
done
# Stock TB-9707F group limit from lpdump. Actual extent fit is tested below.
echo "Total logical bytes $used"
test "$used" -le 8585740288
bash /scripts/check-super.sh
