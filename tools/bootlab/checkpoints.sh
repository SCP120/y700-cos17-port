#!/bin/bash
# Linux image container, signed input read-only, temporary unsigned output.
set -euo pipefail
cd "$(mktemp -d)"
src=/images/vendor.img
file=/etc/init/hw/init.target.rc
blocks=$(dumpe2fs -h "$src" 2>/dev/null | awk '/^Block count:/ {print $3}')
unit=$(dumpe2fs -h "$src" 2>/dev/null | awk '/^Block size:/ {print $3}')
test "$blocks" -gt 0 && test "$unit" -gt 0 || exit 1
head -c "$((blocks * unit))" "$src" > vendor
debugfs -R "dump $file original" vendor
echo '12eb9b41ba6443564c859efb868d3d379928ddc5b08c5bfb36e7c5bd14160523  original' | sha256sum -c -
awk -f /lab/checkpoints.awk original > monitored
debugfs -R "ea_get -f label $file security.selinux" vendor
debugfs -w -f - vendor <<COMMANDS
rm $file
write monitored $file
set_inode_field $file mode 0100644
ea_set -f label $file security.selinux
COMMANDS
debugfs -R "ea_get -f result $file security.selinux" vendor
cmp label result
debugfs -R "cat $file" vendor | cmp monitored -
e2fsck -fn vendor
test ! -e /output/vendor.img
cp vendor /output/vendor.img
