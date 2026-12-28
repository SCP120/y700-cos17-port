#!/bin/bash
# Run from the checkout root. All paths inside the VM are synthetic.
set -euo pipefail
images=${1:?Provide the C.09 signed candidate directory}
work=${2:?Provide an empty diagnostic directory with Image.virt}
test -s "$work/Image.virt"
test ! -e "$work/guest"
mkdir "$work/guest"
guest=$(cd "$work/guest" && pwd)
images=$(cd "$images" && pwd)
lab="$PWD/tools/bootlab"
cp "$work/Image.virt" "$guest/"
# C.09 SHA256SUMS and archive geometry are verified independently of QEMU.
python3 -B - "$images" "$guest" <<'PY'
import pathlib
import struct
import sys

from scripts import ramdisk_stage

images, guest = map(pathlib.Path, sys.argv[1:])
image = (images / "boot.img").read_bytes()
size = struct.unpack_from(">Q", image, len(image) - 52)[0]
sections = ramdisk_stage._sections(image[:size])
(guest / "ramdisk.gz").write_bytes(sections[1])
# The first FDT in the concatenated boot DTBs contains the Android AVB list.
magic, length = struct.unpack_from(">II", sections[4])
if magic != 0xd00dfeed or length > len(sections[4]):
    raise ValueError("Missing control DTB")
(guest / "board.dtb").write_bytes(sections[4][:length])
PY
opts=(--rm --network none --cap-drop ALL --security-opt no-new-privileges
    -v "$images:/images:ro" -v "$lab:/lab:ro")
docker run "${opts[@]}" --platform linux/amd64 -v "$PWD/scratchpad/lead/ota:/tools:ro" \
    -v "$guest:/output" -v "$PWD/scripts:/scripts:ro" y700-avb:local \
    bash -ec 'source /scripts/check-super.sh && cp super.img /output/'
docker run "${opts[@]}" -v "$guest:/diag" -w /diag y700-guest:local bash /lab/disk.sh
docker run "${opts[@]}" -v "$guest:/diag" -w /diag y700-guest:local bash -ec '
    qemu-system-aarch64 -machine virt,gic-version=3,dumpdtb=virt.dtb -cpu cortex-a57 \
        -m 8G -smp 8 -nodefaults -display none -nic none \
        -drive file=vm.raw,if=none,format=raw,id=tb,snapshot=on -device virtio-blk-device,drive=tb
    fdtput -p -t s virt.dtb /firmware/android compatible android,firmware
    fdtput -p -t s virt.dtb /firmware/android/vbmeta compatible android,vbmeta
    fdtput -t s virt.dtb /firmware/android/vbmeta parts "$(fdtget board.dtb /firmware/android/vbmeta parts)"
'
rm "$guest/super.img" "$guest/meta.img"
