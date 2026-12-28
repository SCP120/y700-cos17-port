#!/bin/bash
# Remove Pad Mini panel geometry from an extracted TB-9707F build.
set -euo pipefail
panel=/out/TB9707FPanel.apk
test -s "$panel" && test ! -L "$panel" || exit 1
cd "${1:?Extracted my_product directory}"
# The two my_product images have identical panel inputs under different project IDs.
case "${2-C09}" in
    C09) project=25928 ;;
    EX01-C01) project=25979 ;;
    *) echo 'Unsupported panel donor' >&2; exit 1 ;;
esac
framework=overlay/android_framework_res_overlay.display.product.$project.apk
corners=overlay/oplus_framework_res_overlay.display.product.${project}_sm8845.apk
for file in overlay/*display.product.*.apk; do
    if [[ "$file" != "$framework" && "$file" != "$corners" ]]; then
        echo "Unexpected display overlay: $file" >&2
        exit 1
    fi
done
features=etc/permissions/oplus.product.display_features.xml
for file in "$framework" "$corners" "$features"; do
    test -f "$file" && test ! -L "$file" || exit 1
done
sha256sum -c <<SUMS
5e4a14784791843314c2a800fd8798b4b7edcaf5a52a3547a533cada4bf1edb7  $framework
50df36e2f0918a49ff0f99dbfc9594b8c00f20060c9b1973926a5be8e7387ed6  $corners
b213e6933b85a6afdd540255fb8772ca28680d70ec4e9030f2ddd78814a4c95b  $features
SUMS
test ! -e overlay/TB9707FPanel.apk && test ! -L overlay/TB9707FPanel.apk || exit 1
# Preserve the color mode provider. Reuse the corner overlay inode and label.
work=$(mktemp)
trap 'rm -f "$work"' EXIT
sed -e '/name="oplus.software.display.screen_heteromorphism"/d' \
    -e '/name="oplus.software.display.origin_roundcorner_support"/d' "$features" > "$work"
test -s "$work"
cat "$work" > "$features"
cat "$panel" > "$corners"
mv "$corners" overlay/TB9707FPanel.apk
cmp "$panel" overlay/TB9707FPanel.apk
