/*
 * oldinit: the whole userspace of an older-kernel boot (oldvm.sh). WSL's userspace is glibc 2.39, built for Linux 3.2 and later,
 * so none of it starts on a 2.6 kernel ("FATAL: kernel too old"); this program, linked statically against musl, is /init of a
 * small initramfs instead. The same program, cross-built static for arm64, is the userspace of the 64 KiB-page arm64 guest. It runs the job /job.txt, one command per line (words split on blanks, '#' starts a comment), prints
 * each command and its result on the console, and powers the VM off. Build: musl-gcc -static -O2 -o oldinit oldinit.c
 *
 *   mount DEV DIR TYPE OPTS        mount(2); OPTS '-' for none; DEV vda, vdb, ... (the node is made from /sys/block/DEV/dev)
 *   umount DIR | sync | mkdir PATH | create PATH | echo WORDS...
 *   fill PATH BYTES CHAR           a new file of BYTES bytes of CHAR (every block mapped: a journal inode for `journal=`)
 *   pwrite PATH OFFSET CHAR        one byte at OFFSET
 *   fallocate PATH MODE OFFSET LEN fallocate(2)
 *   setflags PATH HEX              FS_IOC_GETFLAGS, OR in HEX, FS_IOC_SETFLAGS
 *   utime PATH SEC                 atime and mtime to SEC (may be negative), nanoseconds 0
 *   groupadd DIR GROUP BB IB IT BLOCKS RESERVED   EXT4_IOC_GROUP_ADD on the mounted volume DIR (online resize)
 *   verity PATH BLOCKSIZE          FS_IOC_ENABLE_VERITY, SHA-256, no salt, Merkle tree blocks of BLOCKSIZE bytes
 *   stat PATH                      inode, size, blocks, mode
 * A failed command ends the job: its exit is that line's number. The last console line is "oldinit: exit N".
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mount.h>
#include <sys/reboot.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <sys/time.h>
#include <unistd.h>

struct ext4_new_group_input {   /* fs/ext4/ext4.h of v2.6.28 */
	uint32_t group;
	uint64_t block_bitmap;
	uint64_t inode_bitmap;
	uint64_t inode_table;
	uint32_t blocks_count;
	uint16_t reserved_blocks;
	uint16_t unused;
};
#define EXT4_IOC_GROUP_ADD _IOW('f', 8, struct ext4_new_group_input)
struct fsverity_enable_arg {     /* include/uapi/linux/fsverity.h */
	uint32_t version;
	uint32_t hash_algorithm;
	uint32_t block_size;
	uint32_t salt_size;
	uint64_t salt_ptr;
	uint32_t sig_size;
	uint32_t reserved1;
	uint64_t sig_ptr;
	uint64_t reserved2[11];
};
#define FS_IOC_ENABLE_VERITY _IOW('f', 133, struct fsverity_enable_arg)
#define FS_GETFLAGS _IOR('f', 1, long)
#define FS_SETFLAGS _IOW('f', 2, long)

static int devnode(const char *name, char *path, size_t n)
{
	char sys[64], buf[32];
	unsigned ma, mi;
	FILE *f;
	snprintf(sys, sizeof sys, "/sys/block/%s/dev", name);
	snprintf(path, n, "/dev/%s", name);
	if (!(f = fopen(sys, "r")))
		return -1;
	if (!fgets(buf, sizeof buf, f) || sscanf(buf, "%u:%u", &ma, &mi) != 2) {
		fclose(f);
		return -1;
	}
	fclose(f);
	if (mknod(path, S_IFBLK | 0600, makedev(ma, mi)) && errno != EEXIST)
		return -1;
	return 0;
}

static int run(int argc, char **v)
{
	char dev[64];
	int fd, r;
	if (!strcmp(v[0], "mount") && argc == 5) {
		if (devnode(v[1], dev, sizeof dev))
			return -1;
		mkdir(v[2], 0755);
		return mount(dev, v[2], v[3], 0, strcmp(v[4], "-") ? v[4] : NULL);
	}
	if (!strcmp(v[0], "umount") && argc == 2)
		return umount(v[1]);
	if (!strcmp(v[0], "sync") && argc == 1) {
		sync();
		return 0;
	}
	if (!strcmp(v[0], "mkdir") && argc == 2)
		return mkdir(v[1], 0755);
	if (!strcmp(v[0], "create") && argc == 2) {
		if ((fd = open(v[1], O_WRONLY | O_CREAT | O_EXCL, 0644)) < 0)
			return -1;
		return close(fd);
	}
	if (!strcmp(v[0], "echo"))
		return 0;
	if (!strcmp(v[0], "fill") && argc == 4) {
		long long left = atoll(v[2]);
		char buf[65536];
		memset(buf, v[3][0], sizeof buf);
		if ((fd = open(v[1], O_WRONLY | O_CREAT | O_EXCL, 0644)) < 0)
			return -1;
		while (left > 0) {
			ssize_t w = write(fd, buf, left < (long long)sizeof buf ? (size_t)left : sizeof buf);
			if (w <= 0) {
				close(fd);
				return -1;
			}
			left -= w;
		}
		r = fsync(fd);
		close(fd);
		return r;
	}
	if (!strcmp(v[0], "pwrite") && argc == 4) {
		if ((fd = open(v[1], O_WRONLY | O_CREAT, 0644)) < 0)
			return -1;
		r = pwrite(fd, v[3], 1, atoll(v[2])) == 1 ? 0 : -1;
		close(fd);
		return r;
	}
	if (!strcmp(v[0], "fallocate") && argc == 5) {
		if ((fd = open(v[1], O_WRONLY | O_CREAT, 0644)) < 0)
			return -1;
		r = fallocate(fd, atoi(v[2]), atoll(v[3]), atoll(v[4]));
		close(fd);
		return r;
	}
	if (!strcmp(v[0], "setflags") && argc == 3) {
		long flags = 0;
		if ((fd = open(v[1], O_RDONLY)) < 0)
			return -1;
		if ((r = ioctl(fd, FS_GETFLAGS, &flags)) == 0) {
			flags |= strtol(v[2], NULL, 16);
			r = ioctl(fd, FS_SETFLAGS, &flags);
		}
		close(fd);
		return r;
	}
	if (!strcmp(v[0], "utime") && argc == 3) {
		struct timeval tv[2] = {{atoll(v[2]), 0}, {atoll(v[2]), 0}};
		return utimes(v[1], tv);
	}
	if (!strcmp(v[0], "groupadd") && argc == 8) {
		struct ext4_new_group_input in = {
			(uint32_t)atol(v[2]), strtoull(v[3], NULL, 0), strtoull(v[4], NULL, 0), strtoull(v[5], NULL, 0),
			(uint32_t)atol(v[6]), (uint16_t)atoi(v[7]), 0};
		if ((fd = open(v[1], O_RDONLY)) < 0)
			return -1;
		r = ioctl(fd, EXT4_IOC_GROUP_ADD, &in);
		close(fd);
		return r;
	}
	if (!strcmp(v[0], "verity") && argc == 3) {
		struct fsverity_enable_arg a = {.version = 1, .hash_algorithm = 1, .block_size = (uint32_t)atol(v[2])};
		if ((fd = open(v[1], O_RDONLY)) < 0)
			return -1;
		r = ioctl(fd, FS_IOC_ENABLE_VERITY, &a);
		close(fd);
		return r;
	}
	if (!strcmp(v[0], "stat") && argc == 2) {
		struct stat st;
		if (stat(v[1], &st))
			return -1;
		printf("\noldinit:   ino %lu size %lld blocks %lld mode %o\n", (unsigned long)st.st_ino, (long long)st.st_size,
		       (long long)st.st_blocks, st.st_mode);
		return 0;
	}
	errno = EINVAL;
	return -1;
}

int main(void)
{
	char line[1024], *v[16];
	int n = 0, rc = 0;
	FILE *job;
	mkdir("/sys", 0755);
	mkdir("/dev", 0755);
	mount("sysfs", "/sys", "sysfs", 0, NULL);
	setvbuf(stdout, NULL, _IONBF, 0);
	printf("\n");   /* the first line starts clear of the kernel's console output */
	if (!(job = fopen("/job.txt", "r"))) {
		printf("oldinit: no /job.txt\n");
		rc = 1;
	}
	while (!rc && fgets(line, sizeof line, job)) {
		int argc = 0;
		char *p = strchr(line, '#');
		n++;
		if (p)
			*p = 0;
		for (p = strtok(line, " \t\r\n"); p && argc < 15; p = strtok(NULL, " \t\r\n"))
			v[argc++] = p;
		if (!argc)
			continue;
		v[argc] = NULL;
		printf("oldinit: %d:", n);
		for (int i = 0; i < argc; i++)
			printf(" %s", v[i]);
		if (run(argc, v)) {
			printf(" -> error %d (%s)\n", errno, strerror(errno));
			rc = n;
		} else
			printf(" -> ok\n");
	}
	sync();
	printf("oldinit: exit %d\n", rc);
	reboot(RB_POWER_OFF);
	return rc;
}
