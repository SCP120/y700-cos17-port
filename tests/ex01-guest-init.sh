#!/bin/sh
# PID 1 inside the disposable virtual machine only.
[ "$$" = 1 ] && [ -f /linkerconfig/ld.config.txt ] || exit 1
/bin/busybox mount -t devtmpfs devtmpfs /dev
exec </dev/console >/dev/console 2>&1
/bin/busybox mount -t proc proc /proc
/bin/busybox mount -t sysfs sysfs /sys
for target in /vendor/bin/hw/*; do
    echo "BEGIN $target"
    /apex/com.android.runtime/bin/linker --list "$target"
    echo "END $? $target"
done
/bin/busybox reboot -f
