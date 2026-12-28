#!/bin/bash
# Run only inside the isolated ARM64 container. Never launch network services.
set -euo pipefail
test ! -e /linkerconfig/ld.config.txt
test -s /apex/apex-info-list.xml
unset LD_LIBRARY_PATH LD_PRELOAD
runtime=/apex/com.android.runtime
module=/apex/com.android.tethering
# Bootstrap the generator only. Android loads each target with its own configuration.
LD_LIBRARY_PATH=/system/lib64:$runtime/lib64/bionic \
    "$runtime/bin/linkerconfig" --target /linkerconfig
test -s /linkerconfig/ld.config.txt
test -s /linkerconfig/com.android.tethering/ld.config.txt
for target in /system/bin/netd /system/bin/bpfloader "$module/bin/netbpfload"; do
    listing=$("$runtime/bin/linker64" --list "$target")
    echo "Listing $target"
    printf '%s\n' "$listing"
    case "$target" in
        /system/bin/netd) expected=("$module/lib64/libnetd_updatable.so" "$module/lib64/libnetd_resolv.so") ;;
        /system/bin/bpfloader) expected=(/system/lib64/libbpf.so) ;;
        "$module/bin/netbpfload") expected=("$module/lib64/libbpf.so") ;;
    esac
    for path in "${expected[@]}" "$runtime/lib64/bionic/libc.so"; do
        awk -v path="$path" '$2 == "=>" && $3 == path { found=1 } END { exit !found }' <<< "$listing"
    done
done
echo 'Packed EX01 network loader paths passed'
