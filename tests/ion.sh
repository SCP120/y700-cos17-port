#!/bin/bash
set -euo pipefail
cd /work
test -s ion/policy.bin
test "$(grep -c '^/dev/ion ' ion/vendor_file_contexts)" = 1
grep -Fx '/dev/ion    u:object_r:ion_device:s0' ion/vendor_file_contexts
sed '$d' ion/vendor_file_contexts | cmp - vendor.fc
head -c "$(stat -c %s strict/vendor_sepolicy.cil)" ion/vendor_sepolicy.cil | cmp - strict/vendor_sepolicy.cil
tail -c "+$(( $(stat -c %s strict/vendor_sepolicy.cil) + 1 ))" ion/vendor_sepolicy.cil > additions
if [[ ${1:-} == --media ]]; then
    # Only three additional control rules may follow the twelve rendering lines.
    test "$(wc -l <additions)" = 15
    for domain in mediaserver hal_codec2_client hal_codec2_server; do
        grep -Fx "(allow $domain ion_device (chr_file (ioctl read getattr lock map open watch watch_reads)))" additions
    done
    head -12 additions > render.rules
    mv render.rules additions
fi
if [[ ${1:-} == --render || ${1:-} == --media ]]; then
    # Compare to the exact device-trial rules without diagnostic services.
    grep -Fx '(typeattributeset tb_ion_render_app (and (appdomain ) (not (isolated_app_all ))))' additions
    grep -Fx '(allow tb_ion_render_app ion_device (chr_file (ioctl read getattr lock map open watch watch_reads)))' additions
    for domain in surfaceflinger hal_audio hal_camera bootanim system_server; do
        grep -E "^\(allow $domain ion_device " control/system_ext/system_ext_sepolicy.cil | sort -u > original.rule
        grep -E "^\(allow $domain ion_device " additions | cmp - original.rule
    done
    # Four original rules, five control domains and three app attribute statements.
    test "$(wc -l <additions)" = 12
    head -4 additions > baseline.rules
    mv baseline.rules additions
fi
test "$(wc -l <additions)" = 4
test "$(grep -cE '^\(allow hal_(keymaster|gatekeeper|graphics_allocator|graphics_composer) ion_device \(chr_file \(ioctl read getattr lock map open watch watch_reads\)\)\)$' additions)" = 4
test "$(sort -u additions|wc -l)" = 4
if grep -F '(typepermissive ' ion/vendor_sepolicy.cil; then exit 1; fi
grep -F '(allow vendor_sensors ion_device_202604 ' ion/vendor_sepolicy.cil
