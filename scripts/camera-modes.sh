#!/bin/bash
# Import two camera app metadata files only. Keep the Y700 hardware stack.
set -euo pipefail
reference=$(realpath "${1:?Read-only donor ODM reference}")
source=$(realpath "${2:?Staged unsigned Lenovo ODM}")
output=$(realpath -m "${3:?Unused output file}")
test ! -e "$3" && test ! -L "$3" || exit 1
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"
names=(camera_unit_config camera_unit_feature_config.protobuf)
# The two donors share camera IDs but ship different feature tables.
case "${4-C09}" in
    C09) features=ef5716f7892468383ac429b27253d8f81830482045e2b81f5e7a2478e7b4e77f ;;
    EX01-C01) features=79e32f46872852059d87b481cbbdf4492ba1d489be4ef2814412d08cc4cc8ae9 ;;
    *) echo 'Unsupported camera metadata donor' >&2; exit 1 ;;
esac
for f in "${names[@]}"; do
    dump.erofs --cat --path="/etc/camera/config/$f" "$reference" > "$f"
done
sha256sum -c <<SUMS
dd9982f7db76aecd5100aba7190080b9ffedc91582767022fa6eada102166d79  camera_unit_config
$features  camera_unit_feature_config.protobuf
SUMS
cp "$source" staged
debugfs -R 'ea_get -f label /etc security.selinux' staged
printf 'u:object_r:vendor_configs_file:s0\0' | cmp - label
# Both measured Lenovo ODM inputs have one free inode. Four are needed.
header=$(dumpe2fs -h staged 2>/dev/null)
blocks=$(awk '/^Block count:/ {print $3}' <<< "$header")
group=$(awk '/^Blocks per group:/ {print $4}' <<< "$header")
test "$blocks" -lt "$group"
resize2fs staged "$((group + blocks))"
{
    for dir in /etc/camera /etc/camera/config; do
        echo "mkdir $dir"
        echo "set_inode_field $dir mode 040755"
        echo "ea_set -f label $dir security.selinux"
    done
    for f in "${names[@]}"; do
        dst=/etc/camera/config/$f
        echo "write $f $dst"
        echo "set_inode_field $dst mode 0100644"
        echo "ea_set -f label $dst security.selinux"
    done
} | debugfs -w -f - staged
e2fsck -fn staged
for f in "${names[@]}"; do
    debugfs -R "cat /etc/camera/config/$f" staged | cmp - "$f"
done
for f in /etc/camera /etc/camera/config /etc/camera/config/camera_unit_config /etc/camera/config/camera_unit_feature_config.protobuf; do
    debugfs -R "ea_get -f checked-${f##*/} $f security.selinux" staged
    cmp label "checked-${f##*/}"
    debugfs -R "stat $f" staged | grep -E 'User: +0 +Group: +0'
done
cp -n staged "$output"
