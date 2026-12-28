#!/bin/bash
# Restore the signed Media22 files from the pinned memfd build in a fresh directory.
set -euo pipefail
umask 077
if [[ $# != 3 ]]; then
    echo 'Usage: replay.sh MEMFD_DIR PRIVATE_DELTA_DIR NEW_OUTPUT_DIR' >&2
    exit 2
fi
here=$(cd "$(dirname "$0")" && pwd)
prior=$(cd "$1" && pwd)
delta=$(cd "$2" && pwd)
(cd "$prior" && shasum -a 256 -c "$here/memfd.sha256")
(cd "$delta" && shasum -a 256 -c "$here/delta.sha256")
mkdir "$3"
cd "$3"
for part in boot dtbo recovery system; do
    if [[ $(uname -s) == Darwin ]]; then
        cp -c "$prior/$part.img" .
    else
        cp "$prior/$part.img" .
    fi
done
for part in odm product system_ext vbmeta vbmeta_system vendor; do
    # Largest measured delta target is Media22 system_ext.img (987922432 bytes).
    # The product frame exceeds its smaller memfd reference window.
    zstd -q -d --memory=987922432 --patch-from="$prior/$part.img" "$delta/$part.img.zst" -o "$part.img"
done
shasum -a 256 -c "$here/Media22.sha256"
cp "$here/Media22.sha256" SHA256SUMS
