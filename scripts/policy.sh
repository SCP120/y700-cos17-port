#!/bin/bash
# Run inside the offline arm64 container described in docs/policy.md.
set -euo pipefail
umask 077
case ${2-C09} in
    C09|EX01-C01) ;;
    *) exit 1 ;;
esac
cd /work
mkdir control oppo runtime

ext() {
    local image=$1 path=$2 dest=$3
    # debugfs may return success even for a missing file.
    debugfs -R "cat $path" "$image" > "$dest" 2>debugfs.log
    if grep -v '^debugfs [0-9]' debugfs.log >&2 || ! test -s "$dest"; then
        echo "Cannot read $image $path" >&2
        exit 1
    fi
}

ext /c/system.img /system/bin/secilc runtime/secilc
ext /c/system.img /system/apex/com.android.runtime.apex runtime/runtime.apex
unzip -p runtime/runtime.apex apex_payload.img > runtime/payload.img
for file in bin/linker64 lib64/bionic/lib{c,m,dl}.so; do
    ext runtime/payload.img "/$file" "runtime/${file##*/}"
done
chmod 700 runtime/{linker64,secilc}

for file in plat_sepolicy_vers.txt genfs_labels_version.txt plat_pub_versioned.cil vendor_sepolicy.cil; do
    ext /c/vendor.img "/etc/selinux/$file" "control/$file"
done
ext /c/odm.img /etc/selinux/odm_sepolicy.cil control/odm_sepolicy.cil
ext /c/odm.img /etc/selinux/precompiled_sepolicy control/reference.bin
version=$(<control/plat_sepolicy_vers.txt)
genfs=$(<control/genfs_labels_version.txt)
[[ $version == 202604 && $genfs == 202604 ]] || { echo "Unexpected control versions" >&2; exit 1; }

framework=()
for part in system system_ext product; do
    base=/etc/selinux
    files=("${part}_sepolicy.cil" "mapping/$version.cil")
    if [[ $part == system ]]; then
        base=/system/etc/selinux
        files=(plat_sepolicy.cil "mapping/$version.cil" "plat_sepolicy_genfs_$genfs.cil")
    fi
    for file in "${files[@]}"; do
        name=$part/${file##*/}
        framework+=("$name")
        mkdir -p "control/$part" "oppo/$part"
        ext "/c/$part.img" "$base/$file" "control/$name"
        dump.erofs --cat --path="$base/$file" "/d/$part.img" > "oppo/$name"
        test -s "oppo/$name"
    done
done
sha256sum runtime/{linker64,secilc,*.so} control/*.{txt,cil,bin} {control,oppo}/*/*.cil > inputs.sha256

# Read the policy version after the SELinux magic, string length and "SE Linux".
policy_version=$(od -An -tu4 -j16 -N4 control/reference.bin | tr -d ' ')
[[ $policy_version == 30 ]] || exit 1
compile() {
    local source=$1 dest=$2 vendor=$3
    local inputs=("${framework[@]/#/$source/}" control/plat_pub_versioned.cil "$vendor" control/odm_sepolicy.cil)
    printf '%s\n' "${inputs[@]}" > "$dest/inputs.list" || return 1
    LD_LIBRARY_PATH=/work/runtime runtime/linker64 /work/runtime/secilc \
        -v -m -M true -G -c "$policy_version" -o "$dest/policy.bin" -f "$dest/contexts" \
        "${inputs[@]}" > "$dest/compile.log" 2>&1 || return $?
    test -s "$dest/policy.bin" || return 1
    sha256sum "$dest/policy.bin"
}
compile control control control/vendor_sepolicy.cil
cmp control/reference.bin control/policy.bin
if compile oppo oppo control/vendor_sepolicy.cil; then
    exit 0
else
    result=$?
    echo "Unmodified OPPO mix failed ($result), see oppo/compile.log" >&2
    [[ ${1:-} == --strict-probe ]] || exit "$result"
    grep -q '^neverallow check failed' oppo/compile.log || exit "$result"
fi

# Line addresses in the reviewed reduction apply only to this exact vendor file.
echo 'f8c3c359ee214cde8acc024cb48ad0b227142ca65814e799f049fd013b4e7d72  control/vendor_sepolicy.cil' | sha256sum -c -
mkdir strict
if [[ ${2-C09} == EX01-C01 ]]; then
    # C.01 domain.te:1700 rejects the control's domain-wide ashmem open rule.
    echo '153363505e4a7bab7c473e1cacc6b2e9e376eb7fcdc6140422c587662efd9ad9  inputs.sha256' | sha256sum -c -
    sed -f /policy-strict.sed -e '22914d' control/vendor_sepolicy.cil > strict/vendor_sepolicy.cil
else
    sed -f /policy-strict.sed control/vendor_sepolicy.cil > strict/vendor_sepolicy.cil
fi
compile oppo strict strict/vendor_sepolicy.cil
