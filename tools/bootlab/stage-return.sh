#!/bin/bash
# Linux only. Run on a fresh, disposable extraction of the TB-9707F kernel.
set -euo pipefail
lab=$(cd "$(dirname "$0")" && pwd)
cd "${1:?Provide a disposable kernel source tree}"
echo '279b233c44e2f609282cd5532972a58af66d4f9142912985a8fd31ab5d0cc498  kernel/reboot.c' | sha256sum -c -
test ! -e kernel/trial-restart.h
test ! -e kernel/tb_trial.c
test -f kernel/Makefile
cp "$lab/trial-restart.h" kernel/
cp "$lab/return-to-fastboot.c" kernel/tb_trial.c
echo 'obj-y += tb_trial.o' >>kernel/Makefile
sed -i '/^void kernel_restart(char \*cmd)$/i #include "trial-restart.h"
    /^void kernel_restart(char \*cmd)$/,+1 { /^{$/a\    cmd = tb_trial_restart(cmd);
    }' kernel/reboot.c
grep -Fx '    cmd = tb_trial_restart(cmd);' kernel/reboot.c
