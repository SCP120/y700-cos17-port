#!/bin/bash
# Foreground smoke test for the nine verified APKs. No runtime permission grants.
set -euo pipefail
serial=$(cat "${1:?Private serial file}")
test -n "$serial"
device() { adb -s "$serial" shell "$@" </dev/null; }
test "$(device getprop ro.product.model)" = TB-9707F
test "$(device getprop sys.boot_completed)" = 1
test "$(device getprop ro.boot.vbmeta.digest)" = "$(tail -1 "${2:?Verified image log}")"
failed=0
while IFS=$'\t' read -r pkg version _ _ _; do
    [[ $pkg == '#'* ]] && continue
    [[ $pkg =~ ^[A-Za-z0-9_.]+$ ]] || exit 1
    actual=$(device dumpsys package "$pkg" | sed -n 's/^ *versionName=//p' | sed -n '1p')
    if [[ "$actual" != "$version" ]]; then
        echo "$pkg missing or version mismatch"
        failed=1
        continue
    fi
    printf '%s %s ' "$pkg" "$version"
    intent=(-a android.intent.action.MAIN -c android.intent.category.LAUNCHER)
    component=$(device cmd package resolve-activity --brief "${intent[@]}" -p "$pkg" | tail -1)
    if [[ "$component" != "$pkg/"* ]] || ! result=$(device am start -W "${intent[@]}" -n "$component"); then
        echo "launch failed"
        failed=1
        continue
    fi
    echo "$result" | grep -E '^(Status:|LaunchState:|TotalTime:)' | tr '\n' ' ' || true
    focus=$(device dumpsys window | sed -n '/mCurrentFocus/p' | sed -n '1p')
    if [[ "$result" == *'Status: ok'* && "$focus" == *" $pkg/"* ]]; then
        echo "foreground"
    else
        echo "foreground unconfirmed"
        failed=1
    fi
    device input keyevent HOME
done < configs/tb9707f/test-apks.tsv
exit "$failed"
