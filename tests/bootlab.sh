#!/bin/bash
# Verify milestones through vold only. Preserve later errors in the serial log.
set -euo pipefail
log=${1:?Supply the QEMU serial log}
# Both guests reach the same milestones. Pin the chain from tools/bootlab/run.sh
# or the signed EX01 verify.log documented in docs/bootlab.md.
case "${2-C09}" in
    C09) digest=75874d303d3b22abba08a9eec284de359a44d6d3939f374dd4ee7db2d41e6b62 ;;
    EX01-C01) digest=c6fe49a4dbdde878c6f4ab24df1f90cec3f6197a39db433be662c9958310b837 ;;
    *) echo "Unknown boot fixture" >&2; exit 1 ;;
esac
awk -v expected="androidboot.vbmeta.digest=$digest" '
    /Kernel command line:/ {
        boots++
        sub(/\r$/, "")
        for (i = 1; i <= NF; i++) {
            if ($i ~ /^androidboot\.vbmeta\.digest=/) {
                digests++
                if ($i == expected) matches++
            }
        }
    }
    END { exit !(boots == 1 && digests == 1 && matches == 1) }
' "$log" || { echo "Expected a single boot with the selected vbmeta digest" >&2; exit 1; }
grep -F 'init first stage started!' "$log"
grep -F 'Returning avb_handle with status: Success' "$log"
# The assembly has five logical filesystems, each requiring its own verity table.
test "$(grep -c 'Built verity table:' "$log")" -eq 5
grep -F 'init second stage started!' "$log"
grep -E "Service 'apexd-bootstrap'.*exited with status 0 " "$log"
grep -F "starting service 'vold'" "$log"
case "${2-C09}" in
    C09) ;;
    EX01-C01)
        # The clean EX01 trial uses the Y700's three EROFS and two ext4 images.
        for pair in system:erofs system_ext:erofs product:erofs vendor:ext4 odm:ext4; do
            grep -F "target=/${pair%:*},type=${pair#*:})=0: Success" "$log"
        done
        grep -F 'Parsing file /system/etc/init/hw/init.zygote64.rc' "$log"
        for service in boringssl_self_test64_vendor boringssl_self_test64; do
            grep -E "Service '$service' .*exited with status 0 " "$log"
        done
        ;;
esac
if grep -E 'VerificationError|unknown policy capability|Check failed: bootcontrol_init' "$log"; then
    echo 'The early milestones passed with unresolved diagnostic findings.' >&2
fi
