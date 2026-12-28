#!/bin/bash
set -euo pipefail
cd /output
# Release digests from the paired policy and mapping files.
check() {
    local path=precompiled_sepolicy.${1}_sepolicy_and_mapping.sha256
    [[ -f $path && ! -L $path ]]
    [[ $(stat -c '%a %s' "$path") == '644 65' ]]
    printf '%s\n' "$2" | cmp - "$path"
}
case ${1-C09} in
    C09)
        check plat ff615285015d5ee7cb200e77ac54cf07da9b701e1b19c57682b3f2ff7ee5e2a2
        check system_ext a1e411b53ae61f104d4d6e3cf09ea76bf1b0a01424369ff3ede39928bbf7cd4d ;;
    EX01-C01)
        check plat 4fa400e7d806246f05f38ea0f6d5e3f6516958bb410cfa4f2680fdc7df075e5b
        check system_ext b15c0e7c1c66cf75d472d7e9daf64f8b5b31a3e8239902a60137e4f424904224 ;;
    *) exit 1 ;;
esac
check product 790108779ffb40171df31ecb6c2847ffcfe1afcffa99e64f5c17dcab1ea9edb5
