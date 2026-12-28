#!/bin/bash
# C.09 engineering build for the Wi-Fi TB-9707F with the control network stack.
set -euo pipefail
: "${FAKEROOTKEY:?}"
input=${1:?Absolute path of original signed system_ext}
output=${2:?Absolute path of output}
test ! -e "$output" && test ! -L "$output" || exit 1
cd "$(mktemp -d)"
sha256sum -c <<SUMS
e6cecba281cdd4cd4c5f17b7fe97e883f8d2a95c2f45c6a43dda940feb28852b  $input
SUMS
fsck.erofs --xattrs --preserve --extract=tree "$input"
# The donor service shares the network UID with a different signer.
mv tree/priv-app/CellBroadcastService .
mkfs.erofs -T0 -zlz4 "$output" tree > build.log
