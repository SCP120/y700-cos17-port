#!/bin/sh
# Capture public hardware metadata only. adb -d refuses ambiguous USB targets.
set -eu
umask 077
test "$(adb -d shell getprop ro.product.device)" = TB-9707F || {
    echo 'Expected a single USB-connected TB-9707F' >&2
    exit 1
}
mkdir -p out
dest=$(mktemp -d out/stock.XXXXXXXX)
for key in ro.build.fingerprint ro.boot.slot_suffix ro.boot.flash.locked \
    ro.boot.verifiedbootstate ro.virtual_ab.enabled ro.vendor.build.version.sdk \
    ro.vndk.version ro.board.platform ro.soc.model ro.crypto.type ro.crypto.state; do
    value=$(adb -d shell getprop "$key")
    printf '%s=%s\n' "$key" "$value" >> "$dest/properties"
done
adb -d shell lpdump > "$dest/lpdump"
adb -d shell uname -r > "$dest/kernel"
adb -d shell zcat /proc/config.gz > "$dest/kernel.config"
adb -d shell cat /vendor/etc/fstab.qcom > "$dest/fstab.qcom"
adb -d shell ls /dev/block/by-name > "$dest/partitions"
adb -d shell getenforce > "$dest/selinux"
for partition in vendor odm system product system_ext; do
    path="/$partition/etc/vintf"
    if adb -d shell test -d "$path"; then
        mkdir -p "$dest/$partition/etc"
        adb -d pull "$path" "$dest/$partition/etc/" >&2
    fi
done
test -s "$dest/vendor/etc/vintf/manifest.xml"
test -s "$dest/system/etc/vintf/manifest.xml"
printf '%s\n' "$dest"
