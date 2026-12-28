// TB-9707F timed diagnostic kernel only. Never include this in a daily-use image.
#include <linux/init.h>
#include <linux/reboot.h>
#include <linux/syscalls.h>
#include <linux/workqueue.h>

// K6 saw init resume 31 seconds after USB attachment. Return before that retry.
// Arm at kernel late init so the deadline also covers missing USB and post-data hangs.
#define TB_TRIAL_SECONDS 30

static void tb_finish_trial(struct work_struct *work)
{
    pr_info("TB9707F diagnostic returning to bootloader\n");
    ksys_sync();
    kernel_restart("bootloader");
}

static DECLARE_DELAYED_WORK(tb_trial_work, tb_finish_trial);

static int __init tb_arm_trial(void)
{
    return schedule_delayed_work(&tb_trial_work, TB_TRIAL_SECONDS * HZ) ? 0 : -EBUSY;
}
late_initcall(tb_arm_trial);
