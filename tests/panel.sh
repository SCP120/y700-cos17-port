#!/bin/bash
set -euo pipefail
root=${1:?Extracted my_product directory}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/overlay" "$work/etc/permissions"
case "${2-C09}" in
    C09) project=25928; other=EX01-C01 ;;
    EX01-C01) project=25979; other=C09 ;;
    *) exit 1 ;;
esac
cp "$root"/overlay/*display.product.*.apk "$work/overlay/"
feature=etc/permissions/oplus.product.display_features.xml
cp "$root/$feature" "$work/$feature"
echo wrong >> "$work/$feature"
if bash /scripts/panel.sh "$work" "${@:2}"; then exit 1; fi
cp "$root/$feature" "$work/$feature"
if bash /scripts/panel.sh "$work" "$other"; then exit 1; fi
if bash /scripts/panel.sh "$work" unknown; then exit 1; fi
mkdir "$work/mixed"
cp -R "$work/overlay" "$work/etc" "$work/mixed/"
touch "$work/mixed/overlay/oplus_framework_res_overlay.display.product.unexpected.apk"
if bash /scripts/panel.sh "$work/mixed" "${@:2}"; then exit 1; fi
cmp "$root/$feature" "$work/mixed/$feature"
bash /scripts/panel.sh "$work" "${@:2}"
provider=overlay/android_framework_res_overlay.display.product.$project.apk
cmp "$root/$provider" "$work/$provider"
cmp /out/TB9707FPanel.apk "$work/overlay/TB9707FPanel.apk"
test ! -e "$work/overlay/oplus_framework_res_overlay.display.product.${project}_sm8845.apk"
python3 - "$root/$feature" "$work/$feature" <<'PY'
import sys
import xml.etree.ElementTree as ET

before, after = [{x.attrib["name"] for x in ET.parse(p).getroot()} for p in sys.argv[1:]]
assert after and after < before
assert before - after == {
    "oplus.software.display.origin_roundcorner_support",
    "oplus.software.display.screen_heteromorphism",
}
PY
if bash /scripts/panel.sh "$work" "${@:2}"; then exit 1; fi
echo "Panel geometry and unrelated display features verified"
