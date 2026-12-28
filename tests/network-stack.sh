#!/bin/bash
# Run from the repository root with the K9 system and control system mounted.
set -euo pipefail
script=$PWD/scripts/network-stack.sh
cd "$(mktemp -d)"
fsck.erofs --xattrs --preserve --extract=tree "${1:?K9 image}"
apk=tree/system/priv-app/NetworkStack/NetworkStack.apk
cp "$apk" original
getfattr --only-values -n security.selinux "$apk" > label
if bash "$script" tree/system /dev/null; then exit 1; fi
cmp "$apk" original
bash "$script" tree/system "${2:?Control image}"
getfattr --only-values -n security.selinux "$apk" | cmp - label
debugfs -R 'cat /system/priv-app/NetworkStack/NetworkStack.apk' "$2" | cmp - "$apk"
if bash "$script" tree/system "$2"; then exit 1; fi
echo "NetworkStack replacement and rejection checks passed"
