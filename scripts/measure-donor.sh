#!/bin/sh
# Run in an isolated, disposable Linux container under fakeroot.
# /input is the read-only donor image directory. Outputs stay in the container.
set -eu
: "${FAKEROOTKEY:?Run this script under fakeroot to retain Android labels}"
cd "$(mktemp -d)"
trees='my_product my_manifest my_stock my_region my_heytap my_bigball my_carrier my_engineering'
for name in system system_ext product $trees; do
    fsck.erofs --xattrs --preserve --extract="$name" "/input/$name.img"
done
for name in $trees; do
    mount="system/$name"
    if [ ! -d "$mount" ] || [ -L "$mount" ] || [ -n "$(ls -A "$mount")" ]; then
        echo "Expected an empty mount point at $mount" >&2
        exit 1
    fi
    find "$name" -mindepth 1 -maxdepth 1 -exec mv -t "$mount/" -- {} +
done
echo 'Largest directories in KiB'
du -kx --max-depth=2 system/my_stock system/my_product | sort -rn | head
echo 'Framework compatibility matrices'
ls system/system/etc/vintf/compatibility_matrix*.xml
echo 'System label'
getfattr -n security.selinux system/system/bin/init
for name in system system_ext product; do
    mkfs.erofs -d0 -zlz4 "$name.probe" "$name"
    fsck.erofs --extract "$name.probe"
    stat -c '%n %s' "$name.probe"
done
# This second sizing experiment omits removable preloads only in the temporary image.
# It makes no statement about which packages can safely be removed on a real device.
if [ -d system/my_stock/del-app ]; then
    mkfs.erofs -d0 -zlz4 --exclude-path=my_stock/del-app reduced.probe system
    fsck.erofs --extract reduced.probe
    stat -c '%n %s' reduced.probe
fi
# The C.09 directory inventory identified WpsLauncher as the largest my_product preload.
if [ -d system/my_stock/del-app ] && [ -d system/my_product/del-app/WpsLauncher ]; then
    mkfs.erofs -d0 -zlz4 --exclude-path=my_stock/del-app \
        --exclude-path=my_product/del-app/WpsLauncher compact.probe system
    fsck.erofs --extract compact.probe
    stat -c '%n %s' compact.probe
    fsck.erofs --xattrs --preserve --extract=check compact.probe
    test ! -e check/my_stock/del-app
    test ! -e check/my_product/del-app/WpsLauncher
    getfattr --only-values -n security.selinux system/system/bin/init > original.label
    getfattr --only-values -n security.selinux check/system/bin/init > rebuilt.label
    cmp original.label rebuilt.label
    cmp system/system/bin/init check/system/bin/init
fi
