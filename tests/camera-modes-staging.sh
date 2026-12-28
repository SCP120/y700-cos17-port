#!/bin/bash
# Run in y700-images:local with read-only donor and Lenovo images.
set -euo pipefail
donor=$(realpath "${1:?EX01-C01 EROFS ODM}")
source=$(realpath "${2:?Unsigned TB-9707F ext4 ODM}")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"
sha256sum "$source" > original
if bash /scripts/camera-modes.sh "$donor" "$source" wrong; then exit 1; fi
test ! -e wrong
bash /scripts/camera-modes.sh "$donor" "$source" candidate EX01-C01
bash /tests/camera-modes.sh "$source" candidate EX01-C01
mkdir before after
debugfs -R 'rdump / before' "$source"
debugfs -R 'rdump / after' candidate
test -s before/etc/selinux/precompiled_sepolicy
test -s after/etc/camera/config/camera_unit_config
diff -qr before after > changes || test "$?" -eq 1
echo 'Only in after/etc: camera' | diff - changes
debugfs -w -R 'ea_rm /etc/camera/config security.selinux' candidate
if bash /tests/camera-modes.sh "$source" candidate EX01-C01; then exit 1; fi
sha256sum -c original
