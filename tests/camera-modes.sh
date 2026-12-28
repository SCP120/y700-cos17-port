#!/bin/bash
# Compare Lenovo hardware inputs against a disposable camera metadata image.
set -euo pipefail
before=${1:?Original unsigned ODM}
after=${2:?New unsigned ODM}
case "${3-C09}" in
    C09) expected=ef5716f7892468383ac429b27253d8f81830482045e2b81f5e7a2478e7b4e77f ;;
    EX01-C01) expected=79e32f46872852059d87b481cbbdf4492ba1d489be4ef2814412d08cc4cc8ae9 ;;
    *) exit 1 ;;
esac
debugfs -R 'cat /etc/camera/config/camera_unit_feature_config.protobuf' "$after" |
    sha256sum -c <(echo "$expected  -")
debugfs -R 'cat /etc/camera/config/camera_unit_config' "$after" |
    sha256sum -c <(echo 'dd9982f7db76aecd5100aba7190080b9ffedc91582767022fa6eada102166d79  -')
for path in /etc/camera /etc/camera/config /etc/camera/config/{camera_unit_config,camera_unit_feature_config.protobuf}; do
    mode=0644
    [[ $path == /etc/camera/config/* ]] || mode=0755
    info=$(debugfs -R "stat $path" "$after")
    grep -Eq "Mode: +$mode " <<< "$info"
    grep -Eq 'User: +0 +Group: +0 ' <<< "$info"
    grep -Fq 'u:object_r:vendor_configs_file:s0\000"' <<< "$info"
done
for file in /etc/selinux/precompiled_sepolicy /etc/audio_policy_configuration.xml /etc/build.prop; do
    test -n "$(debugfs -R "stat $file" "$before")"
    cmp <(debugfs -R "cat $file" "$before") <(debugfs -R "cat $file" "$after")
done
debugfs -R "cat /etc/camera/config/camera_unit_config" "$after" |
    python3 -c 'import json, sys; assert json.load(sys.stdin)["camera_id_list"] == ["0", "1"]'
debugfs -R "ls -p /etc/camera/config" "$after" |
    awk -F/ '$6 != "." && $6 != ".." && $6 != "" {print $6}' |
    sort | diff - <(printf '%s\n' camera_unit_config camera_unit_feature_config.protobuf)
