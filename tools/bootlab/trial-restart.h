// Only for the disposable TB-9707F diagnostic kernel, never a release kernel.
// Android requests a failure reboot before the diagnostic timer can run.
static char *tb_trial_restart(char *cmd)
{
    if (!cmd || !*cmd || !strcmp(cmd, "reboot"))
        return "bootloader";
    // C.09 init.zygote64.rc requests this target after repeated critical exits.
    if (!strcmp(cmd, "zygote-fatal"))
        return "bootloader";
    // Exact C.09 boot_monitor_service loop reasons observed in the donor.
    if (!strcmp(cmd, "systemui_loop") || !strcmp(cmd, "launcher_loop") ||
        !strcmp(cmd, "ss_loop") || !strcmp(cmd, "normal") ||
        !strcmp(cmd, "ui_repair_abandoned") ||
        !strcmp(cmd, "opex_incremental_disable") || !strcmp(cmd, "pms_restore"))
        return "bootloader";
    // Exact reboot_on_failure targets in C.09 netd.rc and netbpfload.rc.
    if (!strcmp(cmd, "netd1shot-fail") || !strcmp(cmd, "netbpfload-missing"))
        return "bootloader";
    if (strstr(cmd, "failed") && !strstr(cmd, "recovery") &&
        !strstr(cmd, "thermal") && !strstr(cmd, "emergency"))
        return "bootloader";
    return cmd;
}
