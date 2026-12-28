#!/bin/bash
# Exercise the actual diagnostic callback against a host scheduler and no hardware.
set -euo pipefail
work=$(mktemp -d)
trap 'rm -f "$work/test.c" "$work/test"; rmdir "$work"' EXIT
cat >"$work/test.c" <<'C'
#include <assert.h>
#include <errno.h>
#include <string.h>
struct work_struct { int unused; };
static int synced;
static int restarted;
static int scheduled;
static void ksys_sync(void) { assert(!restarted); synced++; }
static void kernel_restart(const char *mode) {
    assert(synced == 1 && strcmp(mode, "bootloader") == 0);
    restarted++;
}
#define __init
#define pr_info(...) ((void)0)
#define late_initcall(fn) static int (*arm)(void) = fn
#define DECLARE_DELAYED_WORK(name, callback) void (*name)(struct work_struct *) = callback
#define HZ 1
#define schedule_delayed_work(work, delay) ((void)(work), assert((delay) == 30), !scheduled++)
C
sed '/^#include /d' tools/bootlab/return-to-fastboot.c >>"$work/test.c"
cat >>"$work/test.c" <<'C'
int main(void) {
    assert(arm() == 0);
    assert(arm() == -EBUSY);
    assert(!synced && !restarted);
    tb_trial_work(NULL);
    assert(synced == 1 && restarted == 1);
}
C
cc -Wall -Werror "$work/test.c" -o "$work/test"
"$work/test"
echo 'Diagnostic scheduling, duplicate rejection, sync and bootloader target passed'
cat >"$work/test.c" <<'C'
#include <assert.h>
#include <string.h>
#include "trial-restart.h"
int main(void) {
    assert(!strcmp(tb_trial_restart(NULL), "bootloader"));
    assert(!strcmp(tb_trial_restart(""), "bootloader"));
    assert(!strcmp(tb_trial_restart("reboot"), "bootloader"));
    assert(!strcmp(tb_trial_restart("zygote-fatal"), "bootloader"));
    assert(!strcmp(tb_trial_restart("recovery,zygote-fatal"), "recovery,zygote-fatal"));
    assert(!strcmp(tb_trial_restart("systemui_loop"), "bootloader"));
    assert(!strcmp(tb_trial_restart("launcher_loop"), "bootloader"));
    assert(!strcmp(tb_trial_restart("normal"), "bootloader"));
    assert(!strcmp(tb_trial_restart("ui_repair_abandoned"), "bootloader"));
    assert(!strcmp(tb_trial_restart("opex_incremental_disable"), "bootloader"));
    assert(!strcmp(tb_trial_restart("pms_restore"), "bootloader"));
    assert(!strcmp(tb_trial_restart("recovery,pms_restore"), "recovery,pms_restore"));
    assert(!strcmp(tb_trial_restart("ss_loop"), "bootloader"));
    assert(!strcmp(tb_trial_restart("recovery,systemui_loop"), "recovery,systemui_loop"));
    assert(!strcmp(tb_trial_restart("netd1shot-fail"), "bootloader"));
    assert(!strcmp(tb_trial_restart("netbpfload-missing"), "bootloader"));
    assert(!strcmp(tb_trial_restart("recovery,netd1shot-fail"), "recovery,netd1shot-fail"));
    assert(!strcmp(tb_trial_restart("netbpfload-failed"), "bootloader"));
    assert(!strcmp(tb_trial_restart("reboot,apexd-failed"), "bootloader"));
    assert(!strcmp(tb_trial_restart("recovery"), "recovery"));
    assert(!strcmp(tb_trial_restart("recovery,failed"), "recovery,failed"));
    assert(!strcmp(tb_trial_restart("thermal"), "thermal"));
    assert(!strcmp(tb_trial_restart("emergency"), "emergency"));
    assert(!strcmp(tb_trial_restart("edl"), "edl"));
}
C
cc -Wall -Werror -Itools/bootlab "$work/test.c" -o "$work/test"
"$work/test"
echo 'Trial failure routing and explicit mode preservation passed'
