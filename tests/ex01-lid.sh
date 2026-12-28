#!/bin/bash
# Run under fakeroot with the original merged exports mounted read-only at /build.
set -euo pipefail
: "${FAKEROOTKEY:?}"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"
fsck.erofs --xattrs --preserve --extract=ext /build/system_ext.erofs
src=stock/media/audio/ui
mkdir -p "$src"
for name in cover.mp3 uncover.mp3; do
    dump.erofs --cat --path="/my_stock/media/audio/ui/$name" /build/system.erofs > "$src/$name"
done
cp "$src/uncover.mp3" original
echo invalid > "$src/uncover.mp3"
if bash /scripts/ex01-lid.sh stock ext; then exit 1; fi
test ! -e ext/media/audio/ui
cp original "$src/uncover.mp3"
bash /scripts/ex01-lid.sh stock ext
if bash /scripts/ex01-lid.sh stock ext; then exit 1; fi
mkfs.erofs -d0 -T0 -Eforce-inode-extended -zlz4hc probe ext > pack.log
fsck.erofs --xattrs --preserve --extract=checked probe
getfattr --only-values -n security.selinux ext/media/audio > label
test -s label
for path in ui ui/cover.mp3 ui/uncover.mp3; do
    file=checked/media/audio/$path
    mode=644
    if [[ $path == ui ]]; then mode=755; else cmp "$src/${path##*/}" "$file"; fi
    test "$(stat -c '%u:%g:%a' "$file")" = "0:0:$mode"
    getfattr --only-values -n security.selinux "$file" | cmp - label
done
diff -qr --no-dereference ext checked
stat -c '%n %s' /build/system_ext.erofs probe
