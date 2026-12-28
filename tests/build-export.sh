#!/bin/bash
# Offline checks on the completed EROFS files, with the original inputs read-only.
set -euo pipefail
cd /output
sha256sum -c SHA256SUMS
read_file() {
    dump.erofs --cat --path="/$2" "$1.erofs"
}
same_file() {
    local part=$1 path=$2 original=$3
    local expected
    expected=$(dump.erofs --cat --path="/${4-$path}" "/ex/$original.img" | sha256sum)
    read_file "$part" "$path" | sha256sum -c <(echo "$expected") --quiet
}
while IFS=$'\t' read -r name expected; do
    part=${name%%/*}
    path=${name#*/}
    if [[ $part == system ]]; then path=$name; fi
    if [[ $expected == /* ]]; then
        test "$(read_file "$part" "$path")" = "$expected"
    else
        read_file "$part" "$path" | sha256sum -c <(echo "$expected  -") --quiet
    fi
done < /config/runtime.tsv
echo 'Runtime manifest passed'
same_file product apex/com.google.android.gmssystem.prodvic.apex product
same_file system my_product/priv-app/Phonesky/Phonesky.apk my_product priv-app/Phonesky/Phonesky.apk
same_file system system/apex/com.google.android.tethering_compressed.apex system
while read -r hash name; do
    case $name in
        product/*) read_file product "${name#product/}" ;;
        my_product/*) read_file system "$name" ;;
        *) exit 1 ;;
    esac | sha256sum -c <(echo "$hash  -") --quiet
done < <(grep -v '  apex/' /config/google.sha256)
echo 'Google packages and policy passed'
for file in /matrices/compatibility_matrix.{7,device}.xml; do
    read_file system "system/etc/vintf/${file##*/}" | cmp - "$file"
done
read_file system system/framework/services.jar | cmp - /review/export.jar
read_file system my_product/overlay/TB9707FPanel.apk | cmp - /out/TB9707FPanel.apk
read_file system my_engineering/etc/security/otacerts.zip | cmp - /review/otacerts.zip
read_file system system/etc/tb9707f_media_profiles.xml | cmp - <(debugfs -R 'cat /etc/media_profiles_V1_0.xml' /control/vendor.img)
read_file system system/lib64/liboplusvideoboostservice.so | sha256sum -c <(echo '2a0756f78d10b00ecce9fc7996f8875f503a0677e063befa32cf2bfac21f67cb  -')
read_file system system/etc/init/hw/init.rc | grep -Fx '    mkdir /dev/stune/audio-app'
read_file system system/etc/init/hw/init.rc | grep -F 'mkdir /dev/stune/top-app'
read_file system my_manifest/build.prop | grep -Fx 'ro.product.model=TB-9707F'
read_file system my_manifest/build.prop | grep -Fx 'ro.build.display.id=OPD2516_17.0.1.200(EX01)'
read_file system my_manifest/build.prop | grep -Fx 'ro.zygote=zygote64'
read_file system my_product/build.prop | grep -Fx 'ro.sf.lcd_density=400'
for cue in cover.mp3 uncover.mp3; do
    same_file system_ext "media/audio/ui/$cue" my_stock
done
read_file product etc/permissions/com.oplus.camera.unit.sdk_product.xml | grep -F 'com.oplus.camera.unit.sdk.adapter'
for path in system_ext/app/OTA product/etc/init/init.oplus.nandswap.rc; do
    # dump.erofs returns success even for missing inodes. Require a readable parent.
    parent=${path%/*}
    listing=$(dump.erofs --ls --path="/${parent#*/}" "${path%%/*}.erofs" 2>&1)
    grep -Eq 'NID +TYPE +FILENAME' <<< "$listing"
    if awk '{print $3}' <<< "$listing" | grep -Fx "${path##*/}"; then exit 1; fi
done
echo 'EX01 userspace readback passed'
