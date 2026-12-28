#!/bin/sh
# Offline research images only. Run under fakeroot inside y700-images:local.
set -eu
: "${FAKEROOTKEY:?Run under fakeroot}"
test -d /output
test -z "$(ls -A /output)"
(cd /input && sha256sum -c /config/C09.sha256)
cd "$(mktemp -d)"
for part in system system_ext product; do
    fsck.erofs --xattrs --preserve --extract="$part" "/input/$part.img"
done
for part in my_product my_manifest my_stock my_region my_heytap my_bigball my_carrier my_engineering; do
    target=system/$part
    test -d "$target" && test ! -L "$target" && test -z "$(ls -A "$target")" || exit 1
    fsck.erofs --xattrs --preserve --extract="$part" "/input/$part.img"
    find "$part" -mindepth 1 -maxdepth 1 -exec mv -t "$target/" -- {} +
done
# Keep the donor updater and its trust roots out of the Lenovo build.
test -f system_ext/app/OTA/OTA.apk
certs=/my_engineering/etc/security/otacerts.zip
test "$(readlink system/system/etc/security/otacerts.zip)" = "$certs"
test -f "system$certs" && test ! -L "system$certs" || exit 1
test -s /trust/otacerts.zip
cat /trust/otacerts.zip > "system$certs"
for file in compatibility_matrix.7.xml compatibility_matrix.device.xml; do
    test -s "/matrices/$file"
    cat "/matrices/$file" > "system/system/etc/vintf/$file"
done
for rc in system/system/etc/init/hw/init.rc system_ext/etc/init/init.oplus.rootdir.rc \
          system_ext/etc/init/init.oplus.debug.rc system_ext/etc/init/system_engineermode.rc; do
    test -f "$rc" && test ! -L "$rc" || exit 1
    awk -f /config/init.awk "$rc" > filtered.rc
    cat filtered.rc > "$rc"
done
for name in my_product my_manifest; do
    prop=system/$name/build.prop
    test -f "$prop" && test ! -L "$prop" || exit 1
    getfattr --only-values -n security.selinux "$prop" > "$name.label"
    awk -f /config/userspace.awk "$prop" > "$name.new"
    # Keep the inode so that the original Android owner, permissions and label survive.
    cat "$name.new" > "$prop"
done
grep -Fx 'ro.product.model=TB-9707F' system/my_manifest/build.prop
grep -Fx 'ro.sf.lcd_density=400' system/my_product/build.prop
test -d system/my_stock/del-app
test -d system/my_product/del-app/WpsLauncher
# The two exclusions are the measured compact configuration in docs/readiness.md.
# Use the same fixed timestamp as the upstream pipa build for repeatable metadata.
mkfs.erofs -T0 -zlz4 --exclude-path=my_stock/del-app \
    --exclude-path=my_product/del-app/WpsLauncher /output/system.erofs system > system.log
for name in product system_ext; do
    if [ "$name" = product ]; then
        # The stock partition inventory contains no OPPO hybridswap block device.
        mkfs.erofs -T0 -zlz4 --exclude-path=etc/init/init.oplus.nandswap.rc \
            /output/product.erofs product > product.log
    else
        mkfs.erofs -T0 -zlz4 --exclude-path=app/OTA /output/system_ext.erofs system_ext > system_ext.log
        fsck.erofs --extract=checked_ext /output/system_ext.erofs
        test ! -e checked_ext/app/OTA
    fi
    fsck.erofs --extract "/output/$name.erofs"
done
fsck.erofs --xattrs --preserve --extract=checked /output/system.erofs
test "$(readlink checked/system/etc/security/otacerts.zip)" = "$certs"
cmp /trust/otacerts.zip "checked$certs"
test ! -e checked/my_stock/del-app
test ! -e checked/my_product/del-app/WpsLauncher
for name in my_product my_manifest; do
    cmp "$name.new" "checked/$name/build.prop"
    getfattr --only-values -n security.selinux "checked/$name/build.prop" > "$name.checked"
    cmp "$name.label" "$name.checked"
done
for file in compatibility_matrix.7.xml compatibility_matrix.device.xml; do
    cmp "/matrices/$file" "checked/system/etc/vintf/$file"
done
cmp system/system/bin/init checked/system/bin/init
getfattr --only-values -n security.selinux system/system/bin/init > init.label
getfattr --only-values -n security.selinux checked/system/bin/init > init.checked
cmp init.label init.checked
cd /output
stat -c '%n %s' ./*.erofs
sha256sum ./*.erofs > SHA256SUMS
