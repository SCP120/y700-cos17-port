#!/bin/sh
# Extract only C.09 tablet userspace. Never deploy images from this tool.
set -eu
input=${1:?Provide the OPD2515 C.09 OTA path}
# Stefan-Atanasov/pipa-cos17-port @ 16dc75c, BUILD.md section 1.3.
expected=e12e53b7960e87685fbb19a9c30024208d376c958d9ad05b415cdf5c98323d50
actual=$(shasum -a 256 < "$input")
if [ "${actual%% *}" != "$expected" ]; then
    echo 'Rejected input. SHA-256 differs from the published OPD2515 C.09 archive.' >&2
    exit 1
fi
tool=out/bin/payload-dumper-go
dest=$(mktemp -d out/OPD2515-C09.XXXXXXXX)
"$tool" -l -m "$input" > "$dest/partitions.txt"
parts=system,system_ext,product,my_product,my_manifest,my_stock,my_region,my_heytap,my_bigball,my_carrier,my_engineering
"$tool" -q -p "$parts" -o "$dest" "$input"
for partition in $(echo "$parts" | tr ',' ' '); do
    test -s "$dest/$partition.img" || {
        echo "Missing image for $partition" >&2
        exit 1
    }
done
printf '%s\n' "$dest"
