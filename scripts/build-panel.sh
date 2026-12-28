#!/bin/bash
# Build from the repository root with a locally held development certificate.
set -euo pipefail
bt=${1:?Android build-tools directory}
framework=${2:?Android SDK android.jar}
key_dir=${3:?External directory containing key.pk8 and key.crt}
output=${4:?New output APK}
test ! -e "$output" && test ! -L "$output" || exit 1
src=configs/tb9707f/panel
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
"$bt/aapt2" compile --dir "$src/res" -o "$work/res.zip"
# Keep both width variants present in the donor even though their values match.
"$bt/aapt2" link --no-resource-deduping --manifest "$src/AndroidManifest.xml" \
    -I "$framework" --min-sdk-version 36 --target-sdk-version 37 \
    -o "$work/unsigned.apk" "$work/res.zip"
"$bt/zipalign" 4 "$work/unsigned.apk" "$work/aligned.apk"
"$bt/apksigner" sign --key "$key_dir/key.pk8" --cert "$key_dir/key.crt" \
    --v4-signing-enabled false --out "$output" "$work/aligned.apk"
"$bt/apksigner" verify "$output"
