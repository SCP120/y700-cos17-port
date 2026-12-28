#!/bin/bash
set -euo pipefail
test ! -e vm.raw
test ! -e meta.img
# Only accept the C.09 trial round-tripped on this tablet. Pinning the disk
# prevents a stale AVB command line being used with a different candidate.
echo 'd9e134ebcc0618329b8e6c75416348cd37c9065c5de3d400a28f12e1e8726e2a  super.img' | sha256sum -c -
(cd /images && sha256sum -c SHA256SUMS)
# MiB-aligned synthetic disk. Physical image sizes come from fastboot, super from lpdump.
# One MiB is the sfdisk default alignment. The remaining guest-only space is sparse.
# The tablet is the 256 GB variant. No private device data is copied.
truncate -s 256G vm.raw
sfdisk vm.raw <<EOF
label: gpt
start=1MiB,size=8192MiB,name=super
start=8193MiB,size=16MiB,name=metadata
start=8209MiB,size=1MiB,name=vbmeta_a
start=8210MiB,size=1MiB,name=vbmeta_system_a
start=8211MiB,size=100MiB,name=recovery_a
start=8311MiB,size=96MiB,name=boot_a
start=8407MiB,size=24MiB,name=dtbo_a
start=8431MiB,size=1MiB,name=misc
start=8432MiB,name=userdata
EOF
truncate -s 16M meta.img
mkfs.ext4 -q -F meta.img
for pair in meta.img:8193 /images/vbmeta.img:8209 /images/vbmeta_system.img:8210 /images/recovery.img:8211 /images/boot.img:8311 /images/dtbo.img:8407 super.img:1; do
 dd if="${pair%:*}" of=vm.raw bs=1M seek="${pair#*:}" conv=notrunc,sparse status=none
done
sfdisk --verify vm.raw
