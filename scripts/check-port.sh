#!/bin/bash
# Google Android CI 17174557 otatools, Android 17. Test the same kernel and hardware for both roots.
set -euo pipefail
export PATH=/tools/bin:$PATH
for variant in control port; do
    root=/reports/$variant
    args=()
    maps=()
    for part in system system_ext product vendor odm; do
        args+=("--${part}_path" "$root/$part")
        maps+=(--dirmap "/$part:$root/$part")
    done
    apex=$(mktemp -d)
    apexd_host --tool_path /tools --apex_path "$apex" "${args[@]}"
    test -s "$apex/apex-info-list.xml"
    echo "$variant APEX inventory"
    grep -c 'moduleName=' "$apex/apex-info-list.xml"
    # Physical TB-9707F first API 30, both SKU properties empty, control kernel 4.19.325.
    checkvintf --check-compat "${maps[@]}" --dirmap "/apex:$apex" \
        --kernel 4.19.325:/control/kernel.config --property ro.product.first_api_level=30 \
        --property ro.boot.product.hardware.sku= --property ro.boot.product.vendor.sku=
done
