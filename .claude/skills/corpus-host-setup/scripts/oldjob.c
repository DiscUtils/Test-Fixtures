/* /init of a 2.6-kernel job (old-vm.sh), after corpus-base-setup's oldinit.c: the VM's whole userspace, linked statically against
 * musl, since these kernels predate what a current glibc asks of them. It runs /job.txt, one operation per line (words split
 * on blanks, '#' starts a comment), and stops at the first one that fails; then it prints the kernel log and ends the VM. A job that ends with
 * a volume mounted leaves it not unmounted; without `poweroff` the caches are synced first.
 *
 *   mount DEV DIR TYPE OPTS    DEV vda, hda, ...; OPTS '-' or comma-separated ("ro", "rw" become mount flags, the rest is data)
 *   remount DIR OPTS | umount DIR
 *   mkdir PATH | rmdir PATH | create PATH | rm PATH | rename OLD NEW | link OLD NEW | symlink TARGET PATH
 *   mknod PATH p | mknod PATH c|b MAJOR MINOR
 *   fill PATH BYTES CHAR       a new file of BYTES bytes of CHAR, fsynced
 *   write PATH OFFSET BYTES CHAR   into PATH (made if missing, never truncated) | append PATH BYTES CHAR
 *   pwrite PATH OFFSET CHAR    one byte | truncate PATH SIZE | fallocate PATH MODE OFFSET LEN
 *   chmod PATH OCTAL | chown PATH UID GID | utime PATH ATIME [MTIME]   seconds, may be negative; MTIME defaults to ATIME
 *   setxattr PATH NAME BYTES CHAR   a value of BYTES bytes of CHAR | removexattr PATH NAME
 *   fsync PATH | sync | drop_caches (2.6.16 and later) | stat PATH
 *   quotaoff DEV u|g           XFS Q_XQUOTAOFF, accounting and enforcement
 *   shutdown DIR [default|logflush|nologflush]   XFS_IOC_GOINGDOWN (logflush, as `xfs_io -c 'shutdown -f'`, when not said)
 *   poweroff                   power off at once: no sync, no unmount; ends the job
 *
 * Console lines, tab-separated: "oldjob-start <line> <op> <args>" before an operation, "oldjob <line> <op> <args> <errno> <info>"
 * after it; "oldjob-log-begin", the kernel log, "oldjob-log-end"; last "oldjob-exit <0|1>".
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/klog.h>
#include <sys/mount.h>
#include <sys/reboot.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/sysmacros.h>
#include <sys/time.h>
#include <sys/xattr.h>
#include <termios.h>
#include <unistd.h>

#define XFS_IOC_GOINGDOWN _IOR('X', 125, uint32_t)	/* fs/xfs/xfs_fs.h */
#define Q_XQUOTAOFF (('X' << 8) + 2)			/* linux/dqblk_xfs.h */

static char info[256];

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
		errno = ENODEV;
		return -1;
	}
	fclose(f);
	if (mknod(path, S_IFBLK | 0600, makedev(ma, mi)) && errno != EEXIST)
		return -1;
	return 0;
}

static unsigned long mount_options(const char *opts, char *data, size_t n)
{
	char copy[1024], *p, *save;
	unsigned long flags = 0;

	data[0] = 0;
	if (!strcmp(opts, "-"))
		return 0;
	snprintf(copy, sizeof copy, "%s", opts);
	for (p = strtok_r(copy, ",", &save); p; p = strtok_r(NULL, ",", &save)) {
		if (!strcmp(p, "ro"))
			flags |= MS_RDONLY;
		else if (strcmp(p, "rw"))
			snprintf(data + strlen(data), n - strlen(data), "%s%s", data[0] ? "," : "", p);
	}
	return flags;
}

/* open, write LEN bytes of C at OFFSET (-1: at the end), close */
static int put(const char *path, int flags, long long offset, long long len, char c, int sync_it)
{
	static char buf[65536];
	int fd, r = 0;

	memset(buf, c, sizeof buf);
	if ((fd = open(path, O_WRONLY | flags, 0644)) < 0)
		return -1;
	if (offset >= 0 && lseek(fd, offset, SEEK_SET) < 0)
		r = -1;
	while (!r && len > 0) {
		ssize_t w = write(fd, buf, len < (long long)sizeof buf ? (size_t)len : sizeof buf);
		if (w <= 0)
			r = -1;
		len -= w;
	}
	if (!r && sync_it)
		r = fsync(fd);
	if (close(fd) && !r)
		r = -1;
	return r;
}

static int on_fd(const char *path, unsigned long request, void *arg)
{
	int fd = open(path, O_RDONLY), r, e;

	if (fd < 0)
		return -1;
	r = request ? ioctl(fd, request, arg) : fsync(fd);
	e = errno;
	close(fd);
	errno = e;
	return r;
}

#define OP(name, n) (!strcmp(v[0], name) && argc == (n) + 1)
#define N(i) strtoll(v[i], NULL, 0)

static int run(int argc, char **v)
{
	char dev[64], data[1024];
	unsigned long flags;
	int fd, r;

	if (OP("mount", 4)) {
		if (devnode(v[1], dev, sizeof dev))
			return -1;
		mkdir(v[2], 0755);
		flags = mount_options(v[4], data, sizeof data);
		return mount(dev, v[2], v[3], flags, data);
	}
	if (OP("remount", 2)) {
		flags = mount_options(v[2], data, sizeof data);
		return mount("none", v[1], "none", flags | MS_REMOUNT, data);
	}
	if (OP("umount", 1))
		return umount(v[1]);
	if (OP("mkdir", 1))
		return mkdir(v[1], 0755);
	if (OP("rmdir", 1))
		return rmdir(v[1]);
	if (OP("create", 1))
		return put(v[1], O_CREAT | O_EXCL, -1, 0, 0, 0);
	if (OP("rm", 1))
		return unlink(v[1]);
	if (OP("rename", 2))
		return rename(v[1], v[2]);
	if (OP("link", 2))
		return link(v[1], v[2]);
	if (OP("symlink", 2))
		return symlink(v[1], v[2]);
	if (OP("mknod", 2) && !strcmp(v[2], "p"))
		return mknod(v[1], S_IFIFO | 0644, 0);
	if (OP("mknod", 4) && (!strcmp(v[2], "c") || !strcmp(v[2], "b")))
		return mknod(v[1], (v[2][0] == 'c' ? S_IFCHR : S_IFBLK) | 0644, makedev(N(3), N(4)));
	if (OP("fill", 3))
		return put(v[1], O_CREAT | O_EXCL, -1, N(2), v[3][0], 1);
	if (OP("write", 4))
		return put(v[1], O_CREAT, N(2), N(3), v[4][0], 0);
	if (OP("append", 3))
		return put(v[1], O_CREAT | O_APPEND, -1, N(2), v[3][0], 0);
	if (OP("pwrite", 3))
		return put(v[1], O_CREAT, N(2), 1, v[3][0], 0);
	if (OP("truncate", 2))
		return truncate(v[1], N(2));
	if (OP("fallocate", 4)) {
		if ((fd = open(v[1], O_WRONLY | O_CREAT, 0644)) < 0)
			return -1;
		r = fallocate(fd, N(2), N(3), N(4));
		close(fd);
		return r;
	}
	if (OP("chmod", 2))
		return chmod(v[1], strtoul(v[2], NULL, 8));
	if (OP("chown", 3))
		return chown(v[1], N(2), N(3));
	if (OP("utime", 2) || OP("utime", 3)) {
		struct timeval tv[2] = {{N(2), 0}, {N(argc - 1), 0}};
		return utimes(v[1], tv);
	}
	if (OP("setxattr", 4)) {
		static char value[65536];
		if (N(3) < 0 || N(3) > (long long)sizeof value) {
			errno = E2BIG;
			return -1;
		}
		memset(value, v[4][0], N(3));
		return setxattr(v[1], v[2], value, N(3), 0);
	}
	if (OP("removexattr", 2))
		return removexattr(v[1], v[2]);
	if (OP("fsync", 1))
		return on_fd(v[1], 0, NULL);
	if (OP("sync", 0)) {
		sync();
		return 0;
	}
	if (OP("drop_caches", 0)) {
		sync();
		return put("/proc/sys/vm/drop_caches", 0, -1, 1, '3', 0);
	}
	if (OP("stat", 1)) {
		struct stat st;
		if (lstat(v[1], &st))
			return -1;
		snprintf(info, sizeof info, "ino=%llu mode=%o links=%llu uid=%u gid=%u size=%lld blocks=%lld atime=%lld mtime=%lld",
			 (unsigned long long)st.st_ino, st.st_mode, (unsigned long long)st.st_nlink, st.st_uid, st.st_gid,
			 (long long)st.st_size, (long long)st.st_blocks, (long long)st.st_atime, (long long)st.st_mtime);
		return 0;
	}
	if (OP("quotaoff", 2) && (!strcmp(v[2], "u") || !strcmp(v[2], "g"))) {
		int group = v[2][0] == 'g';
		unsigned what = group ? 4 | 8 : 1 | 2;	/* XFS_QUOTA_[UG]DQ_ACCT | _ENFD */
		if (devnode(v[1], dev, sizeof dev))
			return -1;
		return syscall(SYS_quotactl, (Q_XQUOTAOFF << 8) | group, dev, 0, &what);
	}
	if (!strcmp(v[0], "shutdown") && (argc == 2 || argc == 3)) {
		uint32_t how = 1;
		if (argc == 3) {
			if (!strcmp(v[2], "default"))
				how = 0;
			else if (!strcmp(v[2], "nologflush"))
				how = 2;
			else if (strcmp(v[2], "logflush")) {
				errno = EINVAL;
				return -1;
			}
		}
		return on_fd(v[1], XFS_IOC_GOINGDOWN, &how);
	}
	errno = EINVAL;	/* no such operation, or the wrong number of words */
	return -1;
}

static void finish(int failed)
{
	static char log[1 << 20];
	int n = klogctl(3, log, sizeof log);	/* SYSLOG_ACTION_READ_ALL */

	printf("\noldjob-log-begin\n");
	if (n > 0 && write(1, log, n) != n)
		printf("\n(kernel log cut short)");
	printf("\noldjob-log-end\noldjob-exit\t%d\n", failed);
	tcdrain(1);
	reboot(RB_AUTOBOOT);	/* qemu runs with -no-reboot: this ends the VM */
}

int main(void)
{
	char line[1024], args[1024], *v[16];
	int n = 0, failed = 0, cut = 0;
	FILE *job;

	mkdir("/sys", 0755);
	mkdir("/proc", 0755);
	mkdir("/dev", 0755);
	mount("sysfs", "/sys", "sysfs", 0, NULL);
	mount("proc", "/proc", "proc", 0, NULL);
	klogctl(8, NULL, 1);	/* console: panics only, so that no message breaks a result line; the log is printed at the end */
	umask(0);
	setvbuf(stdout, NULL, _IONBF, 0);
	if (!(job = fopen("/job.txt", "r"))) {
		printf("\noldjob\t0\t-\t-\t%d\tno /job.txt\n", errno);
		finish(1);
	}
	while (!failed && fgets(line, sizeof line, job)) {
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
		args[0] = 0;
		for (int i = 1; i < argc; i++)
			snprintf(args + strlen(args), sizeof args - strlen(args), "%s%s", i > 1 ? " " : "", v[i]);
		printf("\noldjob-start\t%d\t%s\t%s\n", n, v[0], args);
		if (!strcmp(v[0], "poweroff") && argc == 1) {
			printf("\noldjob\t%d\tpoweroff\t\t0\t\n", n);
			cut = 1;
			break;
		}
		info[0] = 0;
		errno = 0;
		if (run(argc, v)) {
			int e = errno;
			failed = 1;
			printf("\noldjob\t%d\t%s\t%s\t%d\t%s\n", n, v[0], args, e, strerror(e));
		} else
			printf("\noldjob\t%d\t%s\t%s\t0\t%s\n", n, v[0], args, info);
	}
	if (!cut)
		sync();
	finish(failed);
	return 0;
}
