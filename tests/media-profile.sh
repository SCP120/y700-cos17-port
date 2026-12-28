#!/bin/bash
set -euo pipefail
vendor=${1:?Supply the TB-9707F vendor image}
work=$(mktemp -d)
mkdir "$work/etc"
xml="$work/etc/tb9707f_media_profiles.xml"
trap 'rm -f "$work/prop" "$work/expected"; rm -f "$xml"; rmdir "$work/etc" "$work"' EXIT
old=media.settings.xml=/vendor/etc/media_profiles_vendor.xml
new=media.settings.xml=/system/etc/tb9707f_media_profiles.xml
printf '%s\n' 'other=unchanged' "$old" > "$work/prop"
cp "$work/prop" "$work/expected"
if bash scripts/media-profile.sh "$work/prop" /dev/null; then exit 1; fi
test ! -e "$xml"
cmp "$work/prop" "$work/expected"
bash scripts/media-profile.sh "$work/prop" "$vendor"
printf '%s\n' 'other=unchanged' "$new" | cmp - "$work/prop"
if bash scripts/media-profile.sh "$work/prop" "$vendor"; then exit 1; fi
debugfs -R 'cat /etc/media_profiles_V1_0.xml' "$vendor" | cmp - "$xml"
getfattr -n security.selinux --only-values "$xml" | grep -aF 'u:object_r:system_file:s0'
cp "$work/expected" "$work/prop"
if bash scripts/media-profile.sh "$work/prop" "$vendor"; then exit 1; fi
rm "$xml"
printf '%s\n' "$old" "$old" > "$work/prop"
if bash scripts/media-profile.sh "$work/prop" "$vendor"; then exit 1; fi
echo "Profile replacement and invalid input checks passed"
