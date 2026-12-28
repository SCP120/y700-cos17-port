#!/bin/bash
# Run only in an isolated y700-images:local container under fakeroot.
set -euo pipefail
: "${FAKEROOTKEY:?}"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"
for name in my_product system product; do
    fsck.erofs --xattrs --preserve --extract="$name" "/input/$name.img"
done
framework=my_product/overlay/android_framework_res_overlay.display.product.25979.apk
corners=my_product/overlay/oplus_framework_res_overlay.display.product.25979_sm8845.apk
features=my_product/etc/permissions/oplus.product.display_features.xml
panel=my_product/overlay/TB9707FPanel.apk
boost=system/system/lib64/liboplusvideoboostservice.so
getfattr --only-values -n security.selinux "$corners" > panel.label
getfattr --only-values -n security.selinux "$features" > features.label
getfattr --only-values -n security.selinux "$boost" > boost.label
for f in "$framework" my_product/priv-app/Phonesky/Phonesky.apk product/apex/com.google.android.gmssystem.prodvic.apex system/system/apex/com.google.android.tethering_compressed.apex; do
    sha256sum "$f" >> unchanged
done
bash /scripts/panel.sh my_product EX01-C01
bash /scripts/camera-product.sh /input product EX01-C01
bash /scripts/video-boost.sh system/system EX01-C01
cmp /out/TB9707FPanel.apk "$panel"
# Observed C.01 output that passed tests/video-boost.sh with NDK llvm-readelf.
echo "2a0756f78d10b00ecce9fc7996f8875f503a0677e063befa32cf2bfac21f67cb  $boost" | sha256sum -c -
mkdir checked
for name in my_product system product; do
    mkfs.erofs -d0 -T0 -Eforce-inode-extended -zlz4hc "$name.probe" "$name" > "$name.log"
    fsck.erofs --xattrs --preserve --extract="checked/$name" "$name.probe"
    stat -c '%n %s' "$name.probe"
done
(cd checked && sha256sum -c ../unchanged)
test ! -e "checked/$corners" && test ! -L "checked/$corners" || exit 1
for item in panel features boost; do
    f=${!item}
    test -s "$item.label"
    getfattr --only-values -n security.selinux "checked/$f" | cmp "$item.label" -
    cmp "$f" "checked/$f"
done
for f in product/framework/com.oplus.camera.unit.sdk{,.adapter}.jar product/etc/permissions/com.oplus.camera.unit.sdk_product.xml; do
    cmp "$f" "checked/$f"
    getfattr --only-values -n security.selinux "$f" > sdk.label
    test -s sdk.label
    getfattr --only-values -n security.selinux "checked/$f" | cmp sdk.label -
done
echo "EX01 panel, SDK and video fixture roundtrip passed"
