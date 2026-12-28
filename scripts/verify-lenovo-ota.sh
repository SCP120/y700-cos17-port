#!/bin/bash
# Verify Android recovery's detached whole-file signature against the TB-9707F
# release certificate captured from stock /system/etc/security/otacerts.zip.
set -euo pipefail
archive=${1:?Lenovo OTA ZIP required}
trust=${2:?Stock otacerts.zip required}
work=$(mktemp -d out/ota-check.XXXXXXXX)
unzip -p "$trust" releasekey.x509.pem > "$work/stock.pem"
unzip -p "$archive" META-INF/com/android/otacert | cmp - "$work/stock.pem"
unzip -p "$archive" META-INF/com/android/metadata > "$work/metadata"
grep -Fx 'pre-device=TB-9707F' "$work/metadata"
grep -E '^post-build-incremental=TB-9707F_CN_OPEN_USER_.*_T_ZUI_15\.0\.(361|418)_ST_[0-9]+$' "$work/metadata"
# AOSP bootable/recovery/otautil/verifier.cpp defines the six-byte Android
# footer and excludes the ZIP comment length and comment from signed data.
python3 - "$archive" "$work/signature.der" <<'PY' > "$work/length"
import pathlib
import struct
import sys

with open(sys.argv[1], "rb") as source:
    footer = struct.Struct("<HHH")
    total = source.seek(0, 2)
    source.seek(-footer.size, 2)
    signature, marker, comment = footer.unpack(source.read(footer.size))
    if marker != 0xffff or not footer.size < signature <= comment:
        raise ValueError("Invalid Android signature footer")
    source.seek(-comment - 22, 2)  # ZIP end-of-central-directory record, APPNOTE 4.3.16.
    trailer = source.read()
    if not trailer.startswith(b"PK\x05\x06") or trailer.count(b"PK\x05\x06") != 1:
        raise ValueError("Ambiguous ZIP trailer")
    pathlib.Path(sys.argv[2]).write_bytes(trailer[-signature:-footer.size])
    source.seek(0)
    sys.stdout.write(str(total - comment - 2))
PY
head -c "$(cat "$work/length")" "$archive" | openssl cms -verify -inform DER -binary \
    -in "$work/signature.der" -content /dev/stdin -nointern -certfile "$work/stock.pem" \
    -CAfile "$work/stock.pem" -purpose any -out /dev/null
