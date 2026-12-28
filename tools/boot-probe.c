/* TB-9707F RAM boot probe. Only run as /init inside the dedicated test ramdisk. */
#include <linux/reboot.h>
#include <sys/syscall.h>
#include <unistd.h>

int main(void) {
    if (getpid() != 1)
        return 1;
    static const char marker[] = "TB-9707F probe reached userspace\n";
    (void)write(STDERR_FILENO, marker, sizeof(marker) - 1);
    syscall(SYS_reboot, LINUX_REBOOT_MAGIC1, LINUX_REBOOT_MAGIC2,
            LINUX_REBOOT_CMD_RESTART2, "bootloader");
    /* If the named restart is unsupported, request a normal restart. */
    syscall(SYS_reboot, LINUX_REBOOT_MAGIC1, LINUX_REBOOT_MAGIC2,
            LINUX_REBOOT_CMD_RESTART, NULL);
    return 1;
}
