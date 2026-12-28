#!/bin/bash
# Cross-check both subordinate images explicitly even when the host checker
# already recognized the chain descriptors on the parent.
set -euo pipefail
cd /build
sha256sum -c SHA256SUMS
for part in vbmeta vbmeta_system recovery; do
    avbtool info_image --image "$part.img" > "/tmp/$part.info"
    grep -Eq '^Flags: +0$' "/tmp/$part.info"
    grep -Eq '^Algorithm: +SHA256_RSA4096$' "/tmp/$part.info"
    avbtool verify_image --image "$part.img" --key /keys/public.pem --follow_chain_partitions
done
# Group ceiling from slot A lpdump. Raw sums are only a necessary condition.
total=0
for part in vendor odm system system_ext product; do
    total=$((total + $(stat -c %s "$part.img")))
done
echo "Logical partition bytes $total"
test "$total" -le 8585740288
