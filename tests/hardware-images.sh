#!/bin/bash
set -euo pipefail
cd /output
policy=/inputs/policy/run2/strict
if [[ ${1:-} == --ion ]]; then
    policy=/ion
    debugfs -R "cat /etc/selinux/vendor_file_contexts" vendor.ext4 | cmp - /ion/vendor_file_contexts
fi
for image in vendor.ext4 odm.ext4; do
    e2fsck -fn "$image"
done
debugfs -R 'cat /etc/fstab.qcom' vendor.ext4 | cmp - /inputs/ramdisk/fstab.qcom
debugfs -R 'cat /etc/selinux/vendor_sepolicy.cil' vendor.ext4 | cmp - "$policy"/vendor_sepolicy.cil
debugfs -R 'cat /etc/selinux/precompiled_sepolicy' odm.ext4 | cmp - "$policy"/policy.bin
debugfs -R 'ea_list /etc/selinux/precompiled_sepolicy' odm.ext4 | grep -F 'u:object_r:sepolicy_file:s0'
for part in plat system_ext product; do
    file=precompiled_sepolicy.${part}_sepolicy_and_mapping.sha256
    debugfs -R "cat /etc/selinux/$file" odm.ext4 | cmp - "/inputs/policy/companions/$file"
done
