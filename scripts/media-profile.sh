#!/bin/bash
# Offline only. Match the C.09 framework to the TB-9707F vendor camera profiles.
set -euo pipefail
prop=${1:?Supply the extracted system build.prop}
vendor=${2:?Supply the TB-9707F vendor image}
test -f "$prop" && test ! -L "$prop" || exit 1
test "$(grep -c '^media\.settings\.xml=' "$prop")" -eq 1
grep -Fx 'media.settings.xml=/vendor/etc/media_profiles_vendor.xml' "$prop"
target=$(dirname "$prop")/etc/tb9707f_media_profiles.xml
test -d "$(dirname "$target")" && test ! -e "$target" && test ! -L "$target" || exit 1
work=$(mktemp -d)
trap 'rm -f "$work/xml" "$work/prop"; rmdir "$work"' EXIT
debugfs -R 'cat /etc/media_profiles_V1_0.xml' "$vendor" > "$work/xml"
digest=$(sha256sum "$work/xml")
test "${digest%% *}" = 1b8633ef89784aa2d84eacee38525edd5c84282ee6c86a8a14d0bdc98f88b000
# The donor reselects filenames for paths starting with /vendor/etc.
install -m 0644 "$work/xml" "$target"
setfattr -n security.selinux -v '0x753a6f626a6563745f723a73797374656d5f66696c653a733000' "$target"
sed 's|^media\.settings\.xml=/vendor/etc/media_profiles_vendor\.xml$|media.settings.xml=/system/etc/tb9707f_media_profiles.xml|' "$prop" > "$work/prop"
grep -Fx 'media.settings.xml=/system/etc/tb9707f_media_profiles.xml' "$work/prop"
# Retain the inode and Android metadata from the extracted tree.
cat "$work/prop" > "$prop"
