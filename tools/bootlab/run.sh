#!/bin/bash
set -euo pipefail
# virt exposes its PL011 console at 0x09000000. Eight vCPUs and 8 GiB match this TB-9707F.
# C.09 boot ramdisk and the vbmeta chain measured via AOSP avbtool.
# Its root, system and recovery metadata lengths sum to 5248 + 2688 + 2112.
echo 'e7c78bcd1f82bbc5ebff709842c417b8b7b54849bdc54342e14db8161384f415  ramdisk.gz' | sha256sum -c -
args="console=ttyAMA0 earlycon=pl011,0x09000000 loglevel=8 ignore_loglevel printk.devkmsg=on panic=-1"
args+=" androidboot.hardware=qcom androidboot.fstab_suffix=qcom androidboot.slot_suffix=_a"
args+=" androidboot.boot_devices=a003e00.virtio_mmio androidboot.bootdevice=a003e00.virtio_mmio"
args+=" androidboot.verifiedbootstate=orange androidboot.vbmeta.device_state=unlocked"
args+=" androidboot.vbmeta.hash_alg=sha256 androidboot.vbmeta.size=10048"
args+=" androidboot.vbmeta.digest=75874d303d3b22abba08a9eec284de359a44d6d3939f374dd4ee7db2d41e6b62"
args+=" androidboot.force_normal_boot=0 androidboot.init_fatal_reboot_target=bootloader"
# The virtual platform's final virtio-mmio interface appears at a003e00.
exec qemu-system-aarch64 -machine virt,gic-version=3 -cpu cortex-a57 -m 8G -smp 8 -nodefaults \
 -display none -serial stdio -monitor none -nic none -no-reboot -dtb virt.dtb -kernel Image.virt -initrd ramdisk.gz \
 -drive file=vm.raw,if=none,format=raw,id=tb,snapshot=on -device virtio-blk-device,drive=tb \
 -append "$args"
