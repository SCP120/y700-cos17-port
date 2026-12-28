#!/bin/bash
# Stage only the EX01 lid cues at the paths referenced by SettingsProvider.
set -euo pipefail
stock=${1:?Extracted my_stock}
ext=${2:?Extracted system_ext}
audio=$ext/media/audio
src=$stock/media/audio/ui
provider=$ext/priv-app/SettingsProvider/SettingsProvider.apk
test "$(realpath "$audio")" = "$(realpath "$ext")/media/audio"
test "$(realpath "$src")" = "$(realpath "$stock")/media/audio/ui"
test ! -e "$audio/ui" && test ! -L "$audio/ui" || exit 1
test -f "$audio/dumy" && test ! -L "$audio/dumy" && test ! -s "$audio/dumy" || exit 1
echo "0c772ee9511537e46ede733e78ec4d42367ae0a5f681578d355e86be6329423d  $provider" | sha256sum -c -
for name in cover.mp3 uncover.mp3; do
    test -f "$src/$name" && test ! -L "$src/$name" || exit 1
    # Both filenames contain the same verified 48 kHz stereo cue.
    echo "94803e894156a6134d075599630851a03071d75db9caa98fab16afc6e8723283  $src/$name" | sha256sum -c -
done
work=$(mktemp -d "$audio/.lid.XXXXXXXX")
trap 'rm -rf "$work"' EXIT
getfattr --only-values -n security.selinux "$audio" > "$work/label"
test -s "$work/label"
mkdir "$work/ui"
chmod --reference="$audio" "$work/ui"
chown --reference="$audio" "$work/ui"
setfattr -n security.selinux -v "0x$(od -An -tx1 -v "$work/label" | tr -d ' \n')" "$work/ui"
for name in cover.mp3 uncover.mp3; do
    cp -a "$audio/dumy" "$work/ui/$name"
    cat "$src/$name" > "$work/ui/$name"
    cmp "$src/$name" "$work/ui/$name"
    getfattr --only-values -n security.selinux "$work/ui/$name" | cmp - "$work/label"
done
mv -T "$work/ui" "$audio/ui"
