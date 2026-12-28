#!/bin/bash
# Use the target NDK tools to validate each donor ABI against its binder library.
set -euo pipefail
readelf=${1:?NDK llvm-readelf}
dir=${2:?Original and patched libraries}
case "${3-C09}" in
    C09) abis=(lib lib64) ;;
    EX01-C01)
        abis=(lib64)
        echo "70ebb035814a7b0ac8996804dadd74b94ab2ed53ad402ee293f7efe78b374047  $dir/lib64-libbinder_ndk.so" | shasum -a 256 -c
        echo "53d5546ccba7564a90032fe1e7b0ebd37d7346a63e9f38436424f5b2070d3634  $dir/lib64-liboplusvideoboostservice.so" | shasum -a 256 -c
        ;;
    *) exit 1 ;;
esac
for lib in "${abis[@]}"; do
    exports=$("$readelf" --dyn-syms "$dir/$lib-libbinder_ndk.so")
    grep -F 'AServiceManager_checkService@@LIBBINDER_NDK' <<< "$exports"
    source="$dir/$lib-liboplusvideoboostservice.so"
    diff <("$readelf" -l "$source") <("$readelf" -l "$dir/$lib.so")
    diff <("$readelf" -d "$source" | grep -v STRSZ) <("$readelf" -d "$dir/$lib.so" | grep -v STRSZ)
    diff <("$readelf" -V "$source") <("$readelf" -V "$dir/$lib.so")
    original=$("$readelf" --dyn-syms "$dir/$lib-liboplusvideoboostservice.so")
    output=$("$readelf" --dyn-syms "$dir/$lib.so")
    grep -F 'UND AServiceManager_checkService@LIBBINDER_NDK' <<< "$output"
    diff <(awk '{sub(/AServiceManager_getService@/, "AServiceManager_checkService@"); print}' <<< "$original") \
        <(cat <<< "$output")
    "$readelf" -l "$dir/$lib.so" | awk '/LOAD/ && /RWE/ {exit 1}'
done
