#!/bin/bash
# Extract only the VINTF and APEX inputs needed by the Android host checker.
set -euo pipefail
cd "$(mktemp -d)"
for part in vendor odm product system_ext system; do
    for kind in control port; do
        dst=/reports/$kind/$part
        mkdir -p "$dst/etc"
        base=
        if [[ $part == system ]]; then base=/system; fi
        if [[ $kind == port && $part != vendor && $part != odm ]]; then
            fsck.erofs --extract="$part" "/images/$part.erofs"
            cp -r "$part$base/etc/vintf" "$dst/etc/"
            if [[ -d $part$base/apex ]]; then cp -r "$part$base/apex" "$dst/"; fi
        else
            source=/control/$part.img
            if [[ $kind == port ]]; then source=/hardware/$part.ext4; fi
            for folder in etc/vintf apex; do
                debugfs -R "rdump $base/$folder $(dirname "$dst/$folder")" "$source" 2>result
                if grep -vE '^(debugfs [[:digit:]]|.*File not found by ext2_lookup)' result; then exit 1; fi
            done
        fi
    done
done
for kind in control port; do
    test -s "/reports/$kind/vendor/etc/vintf/manifest.xml"
    test -s "/reports/$kind/system/etc/vintf/compatibility_matrix.7.xml"
    test -d "/reports/$kind/system/apex"
done
