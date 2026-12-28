#!/bin/bash
# Inspect ARM64 dependencies only, inside the isolated Android filesystem fixture.
set -euo pipefail
test ! -e /linkerconfig/ld.config.txt
test -s /apex/apex-info-list.xml
unset LD_LIBRARY_PATH LD_PRELOAD
runtime=/apex/com.android.runtime
LD_LIBRARY_PATH=/system/lib64:$runtime/lib64/bionic \
    "$runtime/bin/linkerconfig" --target /linkerconfig
test -s /linkerconfig/ld.config.txt

check_paths() {
    local target=$1 listing path
    shift
    echo "Listing $target"
    listing=$("$runtime/bin/linker64" --list "$target")
    printf '%s\n' "$listing"
    for path in "$@" "$runtime/lib64/bionic/libc.so"; do
        if ! awk -v path="$path" '$2 == "=>" && $3 == path { found=1 } END { exit !found }' <<< "$listing"; then
            echo "Missing $path for $target" >&2
            return 1
        fi
    done
}
check_paths /system/bin/audioserver /system/lib64/{libaudioflinger,libhidlbase}.so
check_paths /system/bin/cameraserver /system/lib64/{libcamera_client,libgui}.so
check_paths /system/bin/mediaserver64 /system/lib64/{libmediaplayerservice,libstagefright}.so
check_paths /vendor/bin/hw/android.hardware.camera.provider@2.4-service_64 \
    /vendor/lib64/{android.hardware.camera.provider@2.4,libhidlbase}.so
check_paths /vendor/bin/hw/vendor.qti.hardware.display.composer-service \
    /vendor/lib64/{libdisplayconfig.qti,libhidlbase}.so /system/lib64/libEGL.so
echo 'Packed EX01 media loader paths passed'
