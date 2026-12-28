#!/bin/bash
# Compare fresh unsigned payloads against their signed counterparts in the parent directory.
set -euo pipefail
cd "${1:?Supply the fresh network image directory}"
# Original image sizes from the K9 verified hashtree descriptors, before AVB padding.
test "$(wc -c <system.img)" -eq 5513469952
test "$(wc -c <product.img)" -eq 166170624
for p in system product; do
    cmp "$p.img" <(head -c "$(wc -c <"$p.img" | tr -d ' ')" "../$p.img")
done
echo 'Both rebuilt EROFS payloads match the signed device trial inputs'
