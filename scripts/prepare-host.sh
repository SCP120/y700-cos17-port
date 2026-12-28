#!/bin/sh
# Run in the checkout root on macOS with Homebrew XZ, Docker and Go installed.
set -eu
mkdir -p out/bin
work=$(mktemp -d out/tools.XXXXXXXX)
docker build -t y700-images:local tools
docker run --rm -i --network none y700-images:local sh < tests/image-tools.sh
# Source checksum from the Homebrew payload-dumper-go 2.1.0 formula.
archive="$work/payload.tar.gz"
curl -fsSL https://github.com/ssut/payload-dumper-go/archive/refs/tags/2.1.0.tar.gz -o "$archive"
echo "a08b778cab580d3e30b4867f9598ffa99b85d63cab2b4dab7a4c29694f04112c  $archive" | shasum -a 256 -c -
tar -xzf "$archive" -C "$work"
output="$PWD/out/bin/payload-dumper-go"
xz=$(brew --prefix xz)
(
    cd "$work/payload-dumper-go-2.1.0"
    CGO_CFLAGS="-I$xz/include" CGO_LDFLAGS="-L$xz/lib" go build -mod=readonly -o "$output" .
)
"$output" -h
# Lowest numbered matrix included in the inspected Android 17 release branch.
base=https://android.googlesource.com/platform/hardware/interfaces/+/0162af698935100a590b7359581ac8b1b80693e5
curl -fsSL "$base/compatibility_matrices/compatibility_matrix.7.xml?format=TEXT" -o "$work/matrix.b64"
base64 -D < "$work/matrix.b64" > out/fcm7.xml
avb=https://android.googlesource.com/platform/external/avb/+/ba2dec4b035b0a3b61c5f8f8a74d86bcd450b1ee
curl -fsSL "$avb/avbtool.py?format=TEXT" -o "$work/avbtool.b64"
base64 -D < "$work/avbtool.b64" > out/bin/avbtool.py
python3 out/bin/avbtool.py version
