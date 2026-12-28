#!/bin/bash
# Offline TB-9707F camera SDK registration using one donor at a time.
set -euo pipefail
source_image=${1:?C.09 merged system image or EX01-C01 image directory}
product=${2:?Extracted product root}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
sdk=com.oplus.camera.unit.sdk
case "${3-C09}" in
    C09) prefix=/my_product/product_overlay ;;
    EX01-C01)
        # OPD2516_11.C.01_1010_202612161300 manifest. The two SDK JARs alone
        # cannot identify the donor because they are identical across regions.
        (cd "$source_image" && sha256sum -c <<'SUMS'
04e31ceb2d1e565043b23af9a67083cddb0cc8f86f5ec5f9c288eb1e854d5cba  my_product.img
08b4abcb575702683a84a2fcf3cc40970fa3c02a6abbc1dfc5749d58b8d4ee9e  product.img
SUMS
        )
        test "$(dump.erofs --cat --path=/system/system_ext "$source_image/system.img")" = /system_ext
        dump.erofs --cat --path=/framework/androidx.camera.extensions.impl.jar \
            "$source_image/system_ext.img" > "$work/androidx.jar"
        (cd "$work" && echo '68e124565aa36e4dfb86b4345d02ec38bf5455dcd36cd278223ccad5d8dc2fc6  androidx.jar' | sha256sum -c -)
        prefix=/product_overlay
        source_image=$source_image/my_product.img
        ;;
    *) echo 'Unsupported camera donor' >&2; exit 1 ;;
esac
files=("framework/$sdk.jar" "framework/$sdk.adapter.jar" "etc/permissions/${sdk}_product.xml")
for f in "${files[@]}"; do
    test ! -e "$product/$f" && test ! -L "$product/$f" || exit 1
    dump.erofs --cat --path="$prefix/$f" "$source_image" > "$work/${f##*/}"
done
(cd "$work" && sha256sum -c <<'SUMS'
4834066c0cb3454e7949a0ceff3de529291396be9bd6bcf61e6f939dbc0637c2  com.oplus.camera.unit.sdk.jar
c33f3a63a868ef632b4a403a669b2b00f2bf7c711c00293edd1f33f6e430ddd3  com.oplus.camera.unit.sdk.adapter.jar
fcde0d8a1595591d6dc679d2c3681b550e9e4609e9a65ab45733bd52ea694072  com.oplus.camera.unit.sdk_product.xml
SUMS
)
# The donor declaration has whitespace after "<?". Use the XML root directly.
sed -i '1d' "$work/${sdk}_product.xml"
for f in "${files[@]}"; do
    case "$f" in
        *.jar) template=framework/ims-ext-common.jar ;;
        *.xml) template=etc/permissions/ims_ext_common.xml ;;
    esac
    test -f "$product/$template" && test ! -L "$product/$template" || exit 1
    getfattr --only-values -n security.selinux "$product/$template" > "$work/label"
    test -s "$work/label"
    cp -a "$product/$template" "$product/$f"
    cat "$work/${f##*/}" > "$product/$f"
    getfattr --only-values -n security.selinux "$product/$f" | cmp - "$work/label"
done
