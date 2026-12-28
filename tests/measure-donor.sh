#!/bin/sh
# Use the disposable Linux container and the same fakeroot session as the probe.
set -eu
mkdir /input system system/system system/system/bin system/system/etc
mkdir system/system/etc/vintf product system_ext
touch system/system/bin/init system/system/etc/vintf/compatibility_matrix.7.xml
setfattr -n security.selinux -v u:object_r:init_exec:s0 system/system/bin/init
for name in my_product my_manifest my_stock my_region my_heytap my_bigball my_carrier my_engineering; do
    mkdir "$name" "system/$name"
    echo "$name" > "$name/build.prop"
done
mkdir my_stock/del-app
mkdir -p my_product/del-app/WpsLauncher
dd if=/dev/urandom of=my_product/del-app/WpsLauncher/sample bs=4096 count=1 status=none
dd if=/dev/urandom of=my_stock/del-app/sample bs=4096 count=1 status=none
for name in system system_ext product my_*; do
    mkfs.erofs -d0 "/input/$name.img" "$name"
done
sh /scripts/measure-donor.sh > report
cat report
test "$(awk '/^reduced.probe / {print $2}' report)" -lt "$(awk '/^system.probe / {print $2}' report)"
grep -F 'u:object_r:init_exec:s0' report
test "$(awk '/^compact.probe / {print $2}' report)" -lt "$(awk '/^reduced.probe / {print $2}' report)"
