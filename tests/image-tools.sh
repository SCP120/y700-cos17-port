#!/bin/sh
# Run inside the disposable image built from tools/Dockerfile.
set -eu
cd "$(mktemp -d)"
mkdir tree
printf 'TB-9707F\n' > tree/board
setfattr -n user.board -v kona tree/board
# A 16 MiB fixture gives mke2fs a journal on the tested Debian e2fsprogs 1.47.2.
mke2fs -q -F -t ext4 -d tree stock.img 16M
e2fsck -fn stock.img
debugfs -R 'cat board' stock.img | cmp - tree/board
debugfs -R 'ea_list board' stock.img | grep -F kona
img2simg stock.img sparse.img
simg2img sparse.img raw.img
cmp stock.img raw.img
mkfs.erofs -zlz4 tablet.erofs tree
fsck.erofs --xattrs --extract=decoded tablet.erofs
cmp decoded/board tree/board
getfattr -n user.board --only-values decoded/board | grep -Fx kona
# metadata for Android labels must survive without privileged mounts
fakeroot sh -eu <<'CHECK'
mkdir labels
touch labels/app
setfattr -n security.selinux -v u:object_r:system_file:s0 labels/app
mkfs.erofs -d0 labels.img labels
fsck.erofs --xattrs --extract=roundtrip labels.img
getfattr --only-values -n security.selinux roundtrip/app | grep -Fx u:object_r:system_file:s0
CHECK
