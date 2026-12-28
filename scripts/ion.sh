#!/bin/bash
# Apply only to a disposable copy of policy/run2. Keep the strict baseline intact.
set -euo pipefail
case ${1:-} in
    ""|--render|--media) ;;
    *) exit 1 ;;
esac
cd /work
sha256sum -c inputs.sha256 >/dev/null
case ${2-C09} in
    C09) expected=7536be09b8cb6f017fb2f07334c32e3433e5be18011c54e4d3a9503dc75d2952 ;;
    EX01-C01)
        echo '153363505e4a7bab7c473e1cacc6b2e9e376eb7fcdc6140422c587662efd9ad9  inputs.sha256' | sha256sum -c -
        expected=500f221d10baf7e86e9ea36ba9ad1278e24eddb5f14f7a342119b00e140193fe ;;
    *) exit 1 ;;
esac
echo "$expected  strict/vendor_sepolicy.cil" | sha256sum -c -
debugfs -R 'dump /etc/selinux/system_ext_file_contexts control.fc' /control/system_ext.img
debugfs -R 'dump /etc/selinux/vendor_file_contexts vendor.fc' /control/vendor.img
sha256sum -c - <<'HASHES'
cebc6cb32c66703d0e2ce32ddd2653fe9f6927511cf36f53ec41cbbf85349505  control.fc
83d695d445a0c1c13ee46dbff571b27a4ef713d99cb58afcaec0a1d4434cce01  vendor.fc
HASHES
mkdir ion
cp vendor.fc ion/vendor_file_contexts
grep -E '^/dev/ion +u:object_r:ion_device:s0$' control.fc >>ion/vendor_file_contexts
cp strict/vendor_sepolicy.cil ion/vendor_sepolicy.cil
# The control system_ext provides the legacy allocator contract for these hardware domains.
for domain in hal_keymaster hal_gatekeeper hal_graphics_allocator hal_graphics_composer; do
    grep -Fx "(allow $domain ion_device (chr_file (ioctl read getattr lock map open watch watch_reads)))" \
        control/system_ext/system_ext_sepolicy.cil >>ion/vendor_sepolicy.cil
done
if [[ ${1:-} == --render || ${1:-} == --media ]]; then
    base=control/system_ext/system_ext_sepolicy.cil
    # Resolve the control's app attribute by membership, never by donor numbering.
    grep -Fx '(typeattributeset base_typeattr_284 (and (appdomain ) (not (isolated_app_all ))))' control/system/plat_sepolicy.cil
    grep -Fx '(allow base_typeattr_284 ion_device (chr_file (ioctl read getattr lock map open watch watch_reads)))' "$base"
    grep -Fx '(allow surfaceflinger ion_device (chr_file (ioctl read getattr lock map open watch watch_reads)))' "$base" >>ion/vendor_sepolicy.cil
    cat >>ion/vendor_sepolicy.cil <<'RULES'
(typeattribute tb_ion_render_app)
(typeattributeset tb_ion_render_app (and (appdomain ) (not (isolated_app_all ))))
(allow tb_ion_render_app ion_device (chr_file (ioctl read getattr lock map open watch watch_reads)))
RULES
    for domain in hal_audio hal_camera bootanim system_server; do
        grep -E "^\(allow $domain ion_device " "$base" | sort -u >>ion/vendor_sepolicy.cil
    done
fi
if [[ ${1:-} == --media ]]; then
    # Match the control media allocator without adding write permission.
    for domain in mediaserver hal_codec2_client hal_codec2_server; do
        grep -Fx "(allow $domain ion_device (chr_file (ioctl read getattr lock map open watch watch_reads)))" \
            "$base" >>ion/vendor_sepolicy.cil
    done
fi
sed 's|^strict/vendor_sepolicy.cil$|ion/vendor_sepolicy.cil|' strict/inputs.list >ion/inputs.list
mapfile -t inputs <ion/inputs.list
version=$(od -An -tu4 -j16 -N4 control/reference.bin | tr -d ' ')
LD_LIBRARY_PATH=/work/runtime runtime/linker64 /work/runtime/secilc \
    -v -m -M true -G -c "$version" -o ion/policy.bin -f ion/contexts \
    "${inputs[@]}" >ion/compile.log 2>&1
test -s ion/policy.bin
