#!/bin/bash
# Build fresh, unsigned filesystem intermediates in an isolated Linux container.
set -euo pipefail
test -z "$(ls -A /output)"
sha256sum -c /config/control.sha256
cd "$(mktemp -d)"

# Read geometry from the pinned EXT superblock, excluding the old AVB tree.
for name in vendor odm; do
    source=/inputs/control/$name.img
    blocks=$(dumpe2fs -h "$source" 2>/dev/null | awk '/^Block count:/ {print $3}')
    unit=$(dumpe2fs -h "$source" 2>/dev/null | awk '/^Block size:/ {print $3}')
    test "$blocks" -gt 0 && test "$unit" -gt 0 || exit 1
    head -c "$((blocks * unit))" "$source" > "$name.ext4"
    e2fsck -fn "$name.ext4"
done

# ODM needs the measured growth in policy bytes rounded up to a filesystem block.
strict=/inputs/policy/run2/strict
if [[ ${1:-} == --ion ]]; then
    sha256sum -c /config/ion.sha256
    strict=/ion
fi
debugfs -R 'dump /etc/selinux/precompiled_sepolicy original.bin' odm.ext4
delta=$(( $(stat -c %s "$strict/policy.bin") - $(stat -c %s original.bin) ))
if ((delta > 0)); then
    resize2fs odm.ext4 "$((blocks + (delta + unit - 1) / unit))"
fi

replace_control_file() {
    local image=$1 path=$2 new=$3
    debugfs -R "stat $path" "$image" > before
    grep -q 'Type: regular.*Mode:  0644' before
    grep -q 'User: *0 *Group: *0' before
    debugfs -R "ea_get -f original.label $path security.selinux" "$image"
    test -s original.label
    # Changes are confined to the disposable local filesystem copy.
    debugfs -w -f - "$image" <<COMMANDS
rm $path
write $new $path
set_inode_field $path mode 0100644
set_inode_field $path uid 0
set_inode_field $path gid 0
ea_set -f original.label $path security.selinux
COMMANDS
    debugfs -R "stat $path" "$image" > after
    grep -q 'Type: regular.*Mode:  0644' after
    grep -q 'User: *0 *Group: *0' after
    diff <(sed -n '/Extended attributes:/,/^EXTENTS:/p' before) <(sed -n '/Extended attributes:/,/^EXTENTS:/p' after)
    debugfs -R "cat $path" "$image" | cmp - "$new"
}

replace_control_file vendor.ext4 /etc/fstab.qcom /inputs/ramdisk/fstab.qcom
if [[ ${1:-} == --ion ]]; then
    replace_control_file vendor.ext4 /etc/selinux/vendor_file_contexts /ion/vendor_file_contexts
fi
replace_control_file vendor.ext4 /etc/selinux/vendor_sepolicy.cil "$strict/vendor_sepolicy.cil"
replace_control_file odm.ext4 /etc/selinux/precompiled_sepolicy "$strict/policy.bin"
for companion in /inputs/policy/companions/precompiled_sepolicy.*.sha256; do
    replace_control_file odm.ext4 "/etc/selinux/${companion##*/}" "$companion"
done
for image in vendor.ext4 odm.ext4; do
    e2fsck -fn "$image"
done
cp vendor.ext4 odm.ext4 /output/
