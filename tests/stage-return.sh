#!/bin/bash
set -euo pipefail
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
tar --wildcards --no-wildcards-match-slash --strip-components=1 -xzf "${1:?Pinned control kernel archive}" -C "$work" '*/kernel/reboot.c' '*/kernel/Makefile'
bash /lab/stage-return.sh "$work"
grep -A2 '^void kernel_restart(char \*cmd)$' "$work/kernel/reboot.c" |grep -Fx '    cmd = tb_trial_restart(cmd);'
grep -Fx 'obj-y += tb_trial.o' "$work/kernel/Makefile"
cmp /lab/trial-restart.h "$work/kernel/trial-restart.h"
cmp /lab/return-to-fastboot.c "$work/kernel/tb_trial.c"
if bash /lab/stage-return.sh "$work" >/dev/null 2>&1; then exit 1; fi
echo 'Pinned source staging and second application rejection passed'
