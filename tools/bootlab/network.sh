#!/bin/bash
# Run under fakeroot using the TB-9707F control and the verified K8 logical images.
set -euo pipefail
: "${FAKEROOTKEY:?}"
test -d /out && test -z "$(ls -A /out)" || exit 1
cd "$(mktemp -d)"
# SHA-256 of the C.09 system and product after AVB assembly.
sha256sum -c <<'SUMS'
ac06fa5978c802a479f55e5e07f6bfb4e6f1a5b6b9656ea1e7f096de4dc6a5d8  /i/system.img
18795598db47299158487189666567097fdf16b5c23b1ff5a663d428c8581756  /i/product.img
SUMS
debugfs -R "dump /system/apex/com.android.tethering.capex control.zip" /c/system.img
unzip -p control.zip original_apex > module.apex
debugfs -R "dump /system/bin/bpfloader loader" /c/system.img
debugfs -R "cat /etc/build.prop" /c/product.img | grep '^ro.bpf.kver_override=' > profile
test "$(wc -l < profile)" -eq 1
# Use the complete Android 17 TB-9707F control set, including its product profile.
sha256sum -c <<'SUMS'
350b5951f0c24227e2c21c222b961c5e07babc45bd05233c36fc54c956fcb2ee  profile
be21b17af869da1b60b2528f3111835359570cb84b398f34474ca57d187a3ce1  module.apex
4ad1f698c4081ef24fd016240f9f7a26c3380335e98a48bccff5af3b3b329078  loader
SUMS
unzip -p module.apex apex_manifest.pb > manifest
for p in system product; do
    fsck.erofs --xattrs --preserve --extract="$p" "/i/$p.img"
done
apex=system/system/apex/com.android.tethering.apex
bin=system/system/bin/bpfloader
prop=product/etc/build.prop
unzip -p "$apex" apex_manifest.pb | cmp - manifest
if grep -q '^ro.bpf.kver_override=' "$prop"; then exit 1; fi
for f in "$apex" "$bin" "$prop"; do
    test -f "$f" && test ! -L "$f" || exit 1
    getfattr --only-values -n security.selinux "$f" > "$(basename "$f").label"
done
cat module.apex > "$apex"
cat loader > "$bin"
printf '\n' >> "$prop"
cat profile >> "$prop"
mkdir checked
for p in product system; do
    # Filesystem UUIDs from the K9 EROFS superblocks for byte-identical rebuilds.
    case "$p" in
        system) uuid=cf906b7f-2763-442f-953e-aa923c002f31 ;;
        product) uuid=45e01d2b-527e-435d-b25e-5e071a083fb9 ;;
    esac
    mkfs.erofs -U "$uuid" -T0 -zlz4 "/out/$p.img" "$p" > "$p.log"
    fsck.erofs --xattrs --preserve --extract="checked/$p" "/out/$p.img"
done
for f in "$apex" "$bin" "$prop"; do
    cmp "$f" "checked/$f"
    getfattr --only-values -n security.selinux "checked/$f" | cmp - "$(basename "$f").label"
    test "$(stat -c %a:%u:%g "$f")" = "$(stat -c %a:%u:%g "checked/$f")"
done
cmp loader "checked/$bin"
cmp module.apex "checked/$apex"
grep '^ro.bpf.kver_override=' "checked/$prop" | cmp - profile
echo "TB-9707F networking files, profile, labels and ownership verified"
