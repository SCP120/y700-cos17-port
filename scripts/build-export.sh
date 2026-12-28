#!/bin/bash
# Offline EX01 C.01 EROFS fixture only. Run in a disposable container.
set -euo pipefail
: "${FAKEROOTKEY:?Run under fakeroot}"
test -d /output && test -z "$(ls -A /output)" || exit 1
export LC_ALL=C
(cd /ex && sha256sum -c /config/images.sha256)
sha256sum -c <<'SUMS'
065e3d4bce1cc4589c5c81acb8367eb95c1d46eae875b8ecb55756343736e01f  /config/runtime.tsv
3522582e59d05b6949c7c77fdc498eb2cf671e3a5b8fc3fca61d923c6d4e5c50  /out/TB9707FPanel.apk
cdf9da86e83736c1312517e560d22e490a1cc6b8e75c0327d7a2bbf42fd22b8a  /review/export.jar
232edb50cb489294d8190312b61e00abc741450ea340bfa9003e3e0c23cf77e5  /review/otacerts.zip
89f6fe72acad6938ac2b445f9eb20188cab3c36e057db15f3d4e56e8cd4f314f  /matrices/compatibility_matrix.7.xml
151b911769e34712708cb39acfcb9f3fa4e43bee7f2d050d46112ce3e0991c7d  /matrices/compatibility_matrix.device.xml
SUMS
cd "$(mktemp -d)"
debugfs -R 'cat /build.prop' /control/vendor.img | sha256sum -c <(echo 'ac336abceda3479d780f2dcee568d5cf4fcfd429ef4f4d33e81f0493004cddbb  -')
# Keep EX01 application ABIs. Stage only the TB-9707F native service dependencies.
for part in system_ext system; do
    fsck.erofs --xattrs --preserve --extract="$part" "/ex/$part.img"
    fsck.erofs --xattrs --preserve --extract=reference "/k44/$part.img"
    root=$part
    src=reference
    if [[ $part == system ]]; then root=system/system; src=reference/system; fi
    for dir in lib bin/bootstrap lib/bootstrap; do
        if [[ -d "$src/$dir" && ! -e "$root/$dir" ]]; then
            test ! -L "$root/$dir"
            mkdir "$root/$dir"
            chmod --reference="$src/$dir" "$root/$dir"
            chown --reference="$src/$dir" "$root/$dir"
            getfattr -n security.selinux --only-values "$src/$dir" > label
            test -s label
            setfattr -n security.selinux -v "0x$(od -An -tx1 -v label | tr -d ' \n')" "$root/$dir"
        fi
    done
    while IFS=$'\t' read -r name expected; do
        [[ ${name%%/*} == "$part" ]] || continue
        path=${name#*/}
        from="$src/$path"
        to="$root/$path"
        case "$path" in
            apex/com.android.runtime.apex|apex/com.android.i18n.apex)
                test -f "$to" && test ! -L "$to" || exit 1 ;;
            lib/*|bin/linker|bin/bootstrap/linker)
                test ! -e "$to" && test ! -L "$to" || exit 1 ;;
            *) exit 1 ;;
        esac
        if [[ $expected == /* ]]; then
            test "$(readlink "$from")" = "$expected"
        else
            echo "$expected  $from" | sha256sum -c --quiet -
        fi
        cp -a --remove-destination "$from" "$to"
    done < /config/runtime.tsv
    rm -r reference
done

for part in product my_product my_manifest my_stock my_region my_heytap my_bigball my_carrier my_engineering; do
    fsck.erofs --xattrs --preserve --extract="$part" "/ex/$part.img"
done
sha256sum -c /config/input.sha256
while read -r _ file; do
    test -f "$file" && test ! -L "$file" || exit 1
    case "$file" in
        *.rc) rule=init.awk ;;
        */build.prop) rule=userspace.awk ;;
        *) exit 1 ;;
    esac
    awk -v source="${file#./}" -f "/config/$rule" "$file" > filtered
    test -s filtered
    cat filtered > "$file"
done < /config/input.sha256
sha256sum -c /config/output.sha256
python3 /scripts/schedtune.py system/system/etc /control/system.img EX01-C01
bash /scripts/media-profile.sh system/system/build.prop /control/vendor.img
bash /scripts/camera-product.sh /ex product EX01-C01
bash /scripts/video-boost.sh system/system EX01-C01
bash /scripts/panel.sh my_product EX01-C01
bash /scripts/ex01-lid.sh my_stock system_ext
# Retain the complete Google APEX including its internal policy.
grep -v '  apex/' /config/google.sha256 | sha256sum -c -
for file in /matrices/compatibility_matrix.{7,device}.xml; do
    cat "$file" > "system/system/etc/vintf/${file##*/}"
done
echo '748a41df076fcf0716699980cbbe7c0c8c75aafb03da691efceeb299097da175  system/system/framework/services.jar' | sha256sum -c -
cat /review/export.jar > system/system/framework/services.jar
cert=my_engineering/etc/security/otacerts.zip
test "$(readlink system/system/etc/security/otacerts.zip)" = "/$cert"
test -f "$cert" && test ! -L "$cert" || exit 1
cat /review/otacerts.zip > "$cert"
for part in my_product my_manifest my_stock my_region my_heytap my_bigball my_carrier my_engineering; do
    test -d "system/$part" && test ! -L "system/$part" && test -z "$(ls -A "system/$part")" || exit 1
    find "$part" -mindepth 1 -maxdepth 1 -exec mv -t "system/$part/" -- {} +
done
# These OPPO-specific components expect the donor partition map and swap device.
test -f system_ext/app/OTA/OTA.apk
test -f product/etc/init/init.oplus.nandswap.rc
for part in product system_ext system; do
    extra=()
    case "$part" in
        product) extra=(--exclude-path=etc/init/init.oplus.nandswap.rc) ;;
        system_ext) extra=(--exclude-path=app/OTA) ;;
    esac
    image="/output/$part.erofs"
    mkfs.erofs -T0 -Eforce-inode-extended -zlz4hc "${extra[@]}" "$image" "$part" > "$part.log"
    fsck.erofs --extract "$image"
    if [[ $part == system ]]; then bash /tests/erofs-links.sh "$image" "$part"; fi
    stat -c '%n %s' "$image"
done
(cd /output && sha256sum -- *.erofs > SHA256SUMS)
