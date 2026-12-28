#!/bin/bash
# Run in the isolated EX01 ARM64 fixture. List ELF dependencies without starting ART.
set -euo pipefail
test ! -e /linkerconfig/ld.config.txt
unset LD_LIBRARY_PATH LD_PRELOAD
runtime=/apex/com.android.runtime
art=/apex/com.android.art
generate() {
    LD_LIBRARY_PATH=/system/lib64:$runtime/lib64/bionic \
        "$runtime/bin/linkerconfig" --target /linkerconfig "$@"
}
# AOSP init/builtins.cpp generates the full config at boot. init/init.cpp
# scopes --strict to the module being loaded in UpdateApexLinkerConfig.
generate
test -s /linkerconfig/ld.config.txt
for module in com.android.art com.android.runtime com.android.tethering; do
    generate --apex "$module" --strict
    test -s "/linkerconfig/$module/ld.config.txt"
    echo "Verified configuration for $module"
done
for target in /system/bin/app_process64 "$art"/bin/{artd,dex2oat64,dalvikvm64,odrefresh}; do
    listing=$("$runtime/bin/linker64" --list "$target")
    if grep -Fq 'libdexfiled.so' <<< "$listing"; then exit 1; fi
    case "${target##*/}" in
        app_process64) expected=/system/lib64/libandroid_runtime.so ;;
        dalvikvm64) expected="$art/lib64/libnativehelper.so" ;;
        *) expected="$art/lib64/libdexfile.so" ;;
    esac
    awk -v path="$expected" '$2 == "=>" && $3 == path { found=1 } END { exit !found }' <<< "$listing"
    echo "Verified $target uses $expected"
done
