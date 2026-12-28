#!/bin/bash
set -euo pipefail
source_rc=${1:?Provide the extracted C.09 vendor init.target.rc}
work=$(mktemp -d)
trap 'rm -f "$work/rc"; rmdir "$work"' EXIT
awk -f tools/bootlab/checkpoints.awk "$source_rc" > "$work/rc"
grep -vE '/config/usb_gadget/tbdiag|^on zygote-start$' "$work/rc" | sed '$d' | cmp "$source_rc" -
test "$(grep -c 'UDC a600000.dwc3' "$work/rc")" = 3
test "$(grep -c 'UDC none' "$work/rc")" = 3
awk '/TB9707F-init$/ {a=NR} /TB9707F-late-fs$/ {b=NR} /mount_all .* --late$/ {c=NR}
    /TB9707F-data-return$/ {d=NR} /^on zygote-start$/ {e=NR}
    END {exit !(a && a<b && b<c && c<d && d<e)}' "$work/rc"
grep -Fx '    rmdir /config/usb_gadget/tbdiag' "$work/rc"
