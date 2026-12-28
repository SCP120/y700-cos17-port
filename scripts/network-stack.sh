#!/bin/bash
# Pair the K9 tethering module with its original TB-9707F shared-UID peer.
set -euo pipefail
system=${1:?Supply the extracted system directory containing priv-app}
control=${2:?Supply the TB-9707F control system image}
apk=priv-app/NetworkStack/NetworkStack.apk
cd "$system"
test -f "$apk" && test ! -L "$apk" || exit 1
work=$(mktemp -d)
trap 'rm -f "$work/peer.apk"; rmdir "$work"' EXIT
debugfs -R "dump /system/$apk $work/peer.apk" "$control"
# apksigner verified that the control APK and the K9 TetheringNext signer match.
sha256sum -c <<SUMS
be21b17af869da1b60b2528f3111835359570cb84b398f34474ca57d187a3ce1  apex/com.android.tethering.apex
a56e302bce85aa996eccb75944ff81fc9c47d8e273a73a1d271a33aa1f7968ac  $apk
a4f9da92f6c0a963e4499dfc88f19a68094aa081bbe922ceefaf8b55244250c3  $work/peer.apk
SUMS
cat "$work/peer.apk" > "$apk"
cmp "$work/peer.apk" "$apk"
