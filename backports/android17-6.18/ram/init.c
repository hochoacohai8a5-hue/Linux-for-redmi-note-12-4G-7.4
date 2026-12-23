// SPDX-License-Identifier: GPL-2.0-only
/* Diagnostic PID 1. No shell, block device, host command channel or device writes. */
#include <nolibc.h>

static void report_udc(void)
{
	DIR *dir = opendir("/sys/class/udc");
	struct dirent entry, *item;
	int err, count = 0;

	if (!dir) {
		puts("UDC class unavailable");
		return;
	}
	while (!(err = readdir_r(dir, &entry, &item)) && item) {
		if (item->d_name[0] == '.')
			continue;
		printf("UDC %s\n", item->d_name);
		count++;
	}
	closedir(dir);
	printf("UDC count=%d scan_error=%d\n", count, err);
}

int main(int argc, char **argv)
{
	struct utsname uts;
	char compatible[128] = { 0 };
	int fd, len = -1;

	if (getpid() != 1)
		return 1;
	puts("ACK618 RAM PID1");
	if (uname(&uts) == 0)
		printf("kernel=%s machine=%s\n", uts.release, uts.machine);
	if (mount("sysfs", "/sys", "sysfs", MS_RDONLY | MS_NOSUID |
		  MS_NOEXEC | MS_NODEV, NULL) < 0) {
		puts("FAIL sysfs");
		goto idle;
	}
	fd = open("/sys/firmware/devicetree/base/compatible", O_RDONLY);
	if (fd >= 0) {
		len = read(fd, compatible, sizeof(compatible) - 1);
		close(fd);
	}
	if (len < 1) {
		puts("FAIL missing DT compatible");
		goto idle;
	}
	printf("board=%s\n", compatible);
	report_udc();
	if (argc == 2 && !strcmp(argv[1], "qemu-poweroff") &&
	    !strcmp(compatible, "linux,dummy-virt")) {
		puts("ACK618 QEMU PID1 PASS");
		reboot(LINUX_REBOOT_CMD_POWER_OFF);
		puts("FAIL poweroff");
	}
idle:
	/* A display-only diagnostic. No shutdown action on hardware. */
	for (;;)
		sleep(30);
}
