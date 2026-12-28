#!/bin/sh
# Values sampled from the verified C.09 build.prop files.
set -eu
config=$PWD/configs/tb9707f/userspace.awk
cd "$(mktemp -d)"
mkdir my_product my_manifest
cat >my_manifest/build.prop <<'INPUT'
ro.product.device=OP6548L1
ro.product.model=OPD2515
ro.product.first_api_level=36
ro.vendor.build.security_patch=2026-11-01
ro.product.vendor.model=OPD2515
ro.build.version.release=17
INPUT
awk -f "$config" my_manifest/build.prop > actual
diff -u - actual <<'EXPECTED'
ro.product.device=tb9707f
ro.product.model=TB-9707F
ro.product.first_api_level=30
ro.build.version.release=17
EXPECTED
cat >my_product/build.prop <<'INPUT'
ro.oplus.display.screenhole.positon=808,31:872,95
ro.oplus.display.screen.heteromorphism=808,0:872,95
ro.product.oplus.cpuinfo=SM8845
ro.sf.lcd_density=420
ro.product.locale=zh-CN
INPUT
awk -f "$config" my_product/build.prop > actual
diff -u - actual <<'EXPECTED'
ro.product.oplus.cpuinfo=SM8250
ro.sf.lcd_density=400
ro.product.locale=zh-CN
EXPECTED
cat >init.rc <<'INPUT'
import /vendor/etc/init/hw/init.${ro.hardware}.rc
import /odm/init.oplus.face.rc
service oplus_sensor_fb /odm/bin/oplus_sensor_fb
    group system
on boot
    start oplus_sensor_fb
    chmod 0666 /mnt/vendor/persist/camera/Rear_camera_info.bin
    symlink /mnt/vendor/persist /storage/persist
    mkdir /data/vendor 0771 root root
on post-fs-data && property:ro.boot.cust=8
    mount ext4 /dev/block/bootdevice/by-name/oem_cust1 /oem ro
service camera /vendor/bin/camera
    class hal
INPUT
awk -f "$(dirname "$config")/init.awk" init.rc > actual
diff -u - actual <<'EXPECTED'
import /vendor/etc/init/hw/init.${ro.hardware}.rc
on boot
    mkdir /data/vendor 0771 root root
service camera /vendor/bin/camera
    class hal
EXPECTED
