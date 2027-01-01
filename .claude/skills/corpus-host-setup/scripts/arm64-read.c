/*
 * arm64-read: the whole userspace of the 64 KiB-page btrfs guest (arm64-read.sh), /init of its initramfs, linked statically.
 * It mounts the btrfs disk of /dev/vda and /dev/vdb read-only, writes every regular file to the other disk as "F <size> <path>\n" and its bytes,
 * ending with "END\n", prints one line per entry on the console and powers off. The last console line is "arm64-read: exit N".
 */
#define _GNU_SOURCE
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/reboot.h>
#include <sys/stat.h>
#include <sys/utsname.h>
#include <unistd.h>

static FILE *out;
static int bad;

static void walk(const char *dir)
{
	DIR *d = opendir(dir);
	struct dirent *e;
	if (!d) {
		printf("arm64-read: opendir %s: %s\n", dir, strerror(errno));
		bad = 1;
		return;
	}
	while ((errno = 0, e = readdir(d))) {
		char p[4096];
		struct stat st;
		if (!strcmp(e->d_name, ".") || !strcmp(e->d_name, ".."))
			continue;
		snprintf(p, sizeof p, "%s/%s", dir, e->d_name);
		if (lstat(p, &st)) {
			printf("arm64-read: stat %s: %s\n", p, strerror(errno));
			bad = 1;
		} else if (S_ISDIR(st.st_mode)) {
			walk(p);
		} else if (S_ISREG(st.st_mode)) {
			static char buf[65536];
			long long left = st.st_size;
			int fd = open(p, O_RDONLY);
			fprintf(out, "F %lld %s\n", left, p + 4);
			while (fd >= 0 && left > 0) {
				ssize_t n = read(fd, buf, sizeof buf);
				if (n <= 0)
					break;
				fwrite(buf, 1, n, out);
				left -= n;
			}
			if (fd < 0 || left) {
				printf("arm64-read: read %s: %s\n", p + 4, strerror(errno));
				bad = 1;
			} else {
				printf("arm64-read: read %lld %s\n", (long long)st.st_size, p + 4);
			}
			if (fd >= 0)
				close(fd);
		}
	}
	if (errno) {
		printf("arm64-read: readdir %s: %s\n", dir, strerror(errno));
		bad = 1;
	}
	closedir(d);
}

int main(void)
{
	struct utsname u;
	setvbuf(stdout, NULL, _IOLBF, 0);
	mount("dev", "/dev", "devtmpfs", 0, NULL);
	sleep(1);
	uname(&u);
	printf("arm64-read: linux %s %s, page size %ld\n", u.release, u.machine, sysconf(_SC_PAGESIZE));
	/* which name a virtio-mmio disk gets depends on the probe order: the btrfs magic tells them apart */
	const char *vol = "/dev/vda", *dst = "/dev/vdb";
	char magic[8] = { 0 };
	int fd = open(vol, O_RDONLY);
	if (fd < 0 || pread(fd, magic, 8, 65536 + 64) != 8 || memcmp(magic, "_BHRfS_M", 8)) {
		vol = "/dev/vdb";
		dst = "/dev/vda";
	}
	if (fd >= 0)
		close(fd);
	if (mount(vol, "/mnt", "btrfs", MS_RDONLY, NULL)) {
		printf("arm64-read: mount: %s\n", strerror(errno));
		bad = 1;
	} else if (!(out = fopen(dst, "w"))) {
		printf("arm64-read: %s: %s\n", dst, strerror(errno));
		bad = 1;
	} else {
		walk("/mnt");
		fprintf(out, "END\n");
		if (fflush(out) || fsync(fileno(out))) {
			printf("arm64-read: write %s: %s\n", dst, strerror(errno));
			bad = 1;
		}
		umount("/mnt");
	}
	printf("arm64-read: exit %d\n", bad);
	sync();
	reboot(RB_POWER_OFF);
	return 1;
}
