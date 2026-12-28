#!/bin/bash
# Exact TB-9707F control and donor-specific strict runs. See docs/policy.md.
set -euo pipefail
cd /work
if [[ ${1-C09} == EX01-C01 ]]; then
sha256sum -c - <<'HASHES'
153363505e4a7bab7c473e1cacc6b2e9e376eb7fcdc6140422c587662efd9ad9  inputs.sha256
bc48e9825a18cebc00dc40b12c2733e248cce31036cd90d728d295edd03728c7  strict/inputs.list
500f221d10baf7e86e9ea36ba9ad1278e24eddb5f14f7a342119b00e140193fe  strict/vendor_sepolicy.cil
3c44060507414463390d1eeee58aef7f927d3da67ea70fac1f600007ddc81b1b  strict/policy.bin
HASHES
else
[[ ${1-C09} == C09 ]] || exit 1
sha256sum -c - <<'HASHES'
34ef605cf25cc6f533a78ff24c42baa30570e365071a3b68c75ef164680eb95f  inputs.sha256
bc48e9825a18cebc00dc40b12c2733e248cce31036cd90d728d295edd03728c7  strict/inputs.list
7536be09b8cb6f017fb2f07334c32e3433e5be18011c54e4d3a9503dc75d2952  strict/vendor_sepolicy.cil
cf5069ed42ad79de24011b65c1411af837fa5e1c987c8e01c7c41d4ab55edcd0  strict/policy.bin
HASHES
fi
sha256sum --quiet -c inputs.sha256
cmp control/reference.bin control/policy.bin

digest() {
    cat "$1/$part/${name}_sepolicy.cil" "$1/$part/202604.cil" | sha256sum | cut -d' ' -f1
}

declare -A hashes
for part in system system_ext product; do
    name=$part
    base=/etc/selinux
    if [[ $part == system ]]; then
        name=plat
        base=/system/etc/selinux
    fi
    file=${name}_sepolicy_and_mapping.sha256
    target=precompiled_sepolicy.$file
    control=$(digest control)
    debugfs -R "cat $base/$file" "/c/$part.img" | cmp - <(printf '%s\n' "$control")
    debugfs -R "cat /etc/selinux/$target" /c/odm.img | cmp - <(printf '%s\n' "$control")
    hashes[$target]=$(digest oppo)
    dump.erofs --cat --path="$base/$file" "/d/$part.img" | cmp - <(printf '%s\n' "${hashes[$target]}")
done

# Verify every source before writing. Repeated runs compare existing files.
set -C
for target in "${!hashes[@]}"; do
    if [[ ! -e /output/$target ]]; then
        printf '%s\n' "${hashes[$target]}" > "/output/$target"
        chmod 0644 "/output/$target"
    fi
    printf '%s\n' "${hashes[$target]}" | cmp - "/output/$target"
    echo "$target verified"
done
