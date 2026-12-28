#!/bin/bash
# Linux arm64, run inside the kernel container with a disposable working tree.
set -euo pipefail
cd /work
echo '6d5618e128cae0661530af595007fbdd6329bf48906aa44587c69bf62d908e35  /diag/linux.tar.gz' | sha256sum -c -
mkdir src virt
tar xzf /diag/linux.tar.gz --strip-components=1 -C src
cd src
# Match the CPU quota reported by nproc inside the build container.
build=(make -j"$(nproc)" O=/work/virt ARCH=arm64 CC=clang LD=ld.lld AR=llvm-ar
    NM=llvm-nm OBJCOPY=llvm-objcopy OBJDUMP=llvm-objdump STRIP=llvm-strip
    READELF=llvm-readelf HOSTCC=clang HOSTCXX=clang++ LLVM=1 LLVM_IAS=1
    CROSS_COMPILE_COMPAT=arm-linux-gnueabi-)
"${build[@]}" ranchu64_defconfig
# Match the control cgroup controllers and EROFS features on the virtual board.
scripts/config --file ../virt/.config -e PSI -e BLK_CGROUP -e CFQ_GROUP_IOSCHED -e MEMCG_SWAP -e MEMCG_SWAP_ENABLED \
    -e SWAP -e EXT4_FS_POSIX_ACL -e EXT4_ENCRYPTION -d RT_GROUP_SCHED -e ZSMALLOC \
    -e ZRAM -e CPUSETS -e CGROUPS -e MEMCG -e MODULES \
    -e BPF_JIT -e BPF_UNPRIV_DEFAULT_OFF -e CGROUP_BPF -e MISC_FILESYSTEMS -e CMA \
    -e DMA_CMA -d NFS_FS -e SERIAL_AMBA_PL011 -e SERIAL_AMBA_PL011_CONSOLE -e VIRTIO_MMIO \
    -e VIRTIO_BLK -e BLK_DEV_INITRD -e DEVTMPFS -e PRINTK_TIME -e EROFS_FS \
    -e EROFS_FS_ZIP -e EROFS_FS_XATTR -e EROFS_FS_SECURITY -e EROFS_FS_POSIX_ACL -e F2FS_FS \
    -e F2FS_FS_SECURITY -e F2FS_FS_XATTR -e F2FS_FS_ENCRYPTION -e FS_ENCRYPTION -e EXT4_FS_SECURITY \
    -e DM_VERITY_FEC -e SECURITY_SELINUX -e SECURITY -e ANDROID_BINDERFS -e EFI_PARTITION \
    -e TMPFS_XATTR -e BPF_SYSCALL -e RD_GZIP -e CONFIGFS_FS -e CRYPTO_SHA256 \
    -e CRYPTO_SHA512 -e CRYPTO_SHA1 -e CRYPTO_AES -e OVERLAY_FS -e IKCONFIG \
    -e IKCONFIG_PROC -e BLK_DEV_LOOP -e DM_SNAPSHOT -e DM_USER -d DEBUG_INFO
"${build[@]}" olddefconfig
"${build[@]}" Image
cp ../virt/arch/arm64/boot/Image /diag/Image.virt
cp ../virt/.config /diag/config.virt
