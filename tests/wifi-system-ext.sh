#!/bin/bash
# Inspect the unsigned EROFS before adding the AVB footer.
set -euo pipefail
cd "$(mktemp -d)"
fsck.erofs --xattrs --preserve --extract=checked "${1:?Output image}"
test ! -e checked/priv-app/CellBroadcastService
test -s checked/priv-app/CellBroadcastReceiver/CellBroadcastReceiver.apk
getfattr --only-values -n security.selinux checked/etc/build.prop | grep -aF 'u:object_r:'
echo "Wi-Fi system_ext verification passed"
