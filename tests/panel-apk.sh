#!/bin/bash
set -euo pipefail
bt=${1:?Android build-tools directory}
apk=${2:?Signed panel overlay}
"$bt/apksigner" verify "$apk"
"$bt/zipalign" -c 4 "$apk"
resources=$("$bt/aapt2" dump resources "$apk")
grep -F 'Package name=local.tb9707f.panel' <<< "$resources"
grep -A1 'dimen/rounded_corner_radius$' <<< "$resources" | grep -F '() 0.000000dp'
for width in sw640dp sw755dp; do
    test "$(grep -Fc "($width) 32.000000dp" <<< "$resources")" = 2
done
for name in config_mainBuiltInDisplayCutout config_mainBuiltInDisplayCutoutRectApproximation; do
    grep -A1 "string/$name$" <<< "$resources" | grep -F '() ""'
done
if grep -F 'config_availableColorModes' <<< "$resources"; then exit 1; fi
