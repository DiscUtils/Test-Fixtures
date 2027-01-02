/* Helper of libreiserfs-read.py: the protocol is described in outside_common.py.
 * A token starting with '/' is looked up by path with the library; "dirid:objectid" is opened
 * by key. One child per request, so that a crash of the library costs one object. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <fcntl.h>
#include <unistd.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <dal/file_dal.h>
#include <reiserfs/reiserfs.h>

#define MAX_FILE (256u << 20)

static char lasterr[600];

static reiserfs_exception_option_t handler(reiserfs_exception_t *ex) {
	snprintf(lasterr, sizeof(lasterr), "%s", libreiserfs_exception_message(ex));
	return (ex->options & EXCEPTION_IGNORE) ? EXCEPTION_IGNORE : EXCEPTION_CANCEL;
}

static void hex(const void *p, size_t n) {
	const unsigned char *s = p;
	if (!n) { putchar('-'); return; }
	while (n--) printf("%02x", *s++);
}

static void result(int ok, char type, long long size, const char *err) {
	printf("R %d %c ", ok, type);
	if (size < 0) printf("-"); else printf("%lld", size);
	putchar(' ');
	if (ok) putchar('-'); else hex(err, strlen(err));
	putchar('\n');
}

static void fail(char type, long long size, const char *what) {
	char m[900];
	snprintf(m, sizeof(m), "%s%s%s", what, lasterr[0] ? ": " : "", lasterr);
	result(0, type, size, m);
}

static reiserfs_object_t *open_token(reiserfs_fs_t *fs, const char *token) {
	reiserfs_object_t *o;
	unsigned int dirid, objid;

	if (token[0] == '/')
		return reiserfs_object_create(fs, token, 1);
	if (sscanf(token, "%u:%u", &dirid, &objid) != 2 || !(o = calloc(1, sizeof(*o))))
		return NULL;
	o->fs = fs;
	o->path = reiserfs_path_create(MAX_HEIGHT);
	reiserfs_key_form(&o->key, dirid, objid, SD_OFFSET, KEY_TYPE_SD, reiserfs_fs_format(fs));
	return reiserfs_object_find_stat(o) ? o : NULL;
}

static void do_list(reiserfs_object_t *o) {
	reiserfs_dir_t dir;
	static reiserfs_dir_entry_t e;
	unsigned long count = 0;

	memset(&dir, 0, sizeof(dir));
	dir.essence = o;
	if (!reiserfs_dir_rewind(&dir)) { fail('d', -1, "dir_rewind_failed"); return; }
	while (reiserfs_dir_read(&dir, &e)) {
		char token[32];
		if (++count > 1000000) { fail('d', -1, "endless_folder"); return; }
		if (reiserfs_dir_entry_hidden(&e)) continue;
		snprintf(token, sizeof(token), "%u:%u", get_de_dirid(&e.de), get_de_objectid(&e.de));
		printf("N ");
		hex(e.de_name, strnlen(e.de_name, sizeof(e.de_name)));
		putchar(' ');
		hex(token, strlen(token));
		putchar('\n');
	}
	result(1, 'd', -1, "");
}

static void do_read(reiserfs_object_t *o) {
	unsigned int mode = o->stat.st_mode;
	unsigned long long size = o->stat.st_size, got = 0;
	reiserfs_file_t file;
	char type, *buf;

	switch (mode & S_IFMT) {
	case S_IFREG: type = 'f'; break;
	case S_IFLNK: type = 'l'; break;
	case S_IFDIR: result(1, 'd', -1, ""); return;
	case S_IFCHR: result(1, 'c', -1, ""); return;
	case S_IFBLK: result(1, 'b', -1, ""); return;
	case S_IFIFO: result(1, 'p', -1, ""); return;
	case S_IFSOCK: result(1, 's', -1, ""); return;
	default: fail('?', -1, "unknown_mode"); return;
	}
	if (size > MAX_FILE) { fail(type, size, "too_large"); return; }
	/* larger than asked for: the library's indirect read copies whole blocks */
	buf = calloc(1, size + 65536);
	if (size) {
		memset(&file, 0, sizeof(file));
		file.essence = o;
		file.size = size;
		if (!reiserfs_file_rewind(&file)) { fail(type, size, "file_rewind_failed"); return; }
		got = reiserfs_file_read(&file, buf, size);
	}
	if (got != size) {
		char m[64];
		snprintf(m, sizeof(m), "read_%llu_bytes", got);
		fail(type, size, m);
		return;
	}
	printf("D %llu\n", size);
	fwrite(buf, 1, size, stdout);
	result(1, type, size, "");
}

static void do_request(reiserfs_fs_t *fs, char cmd, const char *token) {
	reiserfs_object_t *o;

	lasterr[0] = 0;
	if (!(o = open_token(fs, token))) { fail('?', -1, "not_opened"); return; }
	if (cmd == 'l') do_list(o); else do_read(o);
}

int main(int argc, char **argv) {
	dal_t *dal;
	reiserfs_fs_t *fs = NULL;
	char *line = NULL;
	size_t cap = 0;
	const char *version, *label, *uuid;

	if (argc != 2) return 64;
	alarm(60);
	libreiserfs_exception_set_handler(handler);
	dal = file_dal_open(argv[1], DEFAULT_BLOCK_SIZE, O_RDONLY);
	/* no journal dal: nothing here replays it, and with one the library refuses a volume
	 * whose journal size is not the default ("journal on separate device") */
	if (dal) fs = reiserfs_fs_open_fast(dal, NULL);
	if (!fs) {
		const char *m = lasterr[0] ? lasterr : "could not open the file system";
		printf("M refused "); hex(m, strlen(m)); putchar('\n');
		return 0;
	}
	version = libreiserfs_get_version();
	label = reiserfs_fs_label(fs);
	uuid = reiserfs_fs_uuid(fs);
	printf("M ok "); hex(version, strlen(version));
	putchar(' ');
	if (label) hex(label, strnlen(label, 16)); else putchar('-');
	putchar(' ');
	if (uuid && reiserfs_fs_format(fs) == FS_FORMAT_3_6) {
		char u[40], *p = u;
		int i;
		for (i = 0; i < 16; i++) {
			if (i == 4 || i == 6 || i == 8 || i == 10) *p++ = '-';
			p += sprintf(p, "%02x", (unsigned char)uuid[i]);
		}
		hex(u, strlen(u));
	} else
		putchar('-');
	putchar('\n');
	fflush(stdout);

	while (getline(&line, &cap, stdin) > 2) {
		static char token[70000];
		size_t i, n = strcspn(line + 2, "\n") / 2;
		pid_t pid;
		int status = 0;

		if (n >= sizeof(token)) n = sizeof(token) - 1;
		for (i = 0; i < n; i++) {
			unsigned int c;
			sscanf(line + 2 + 2 * i, "%2x", &c);
			token[i] = c;
		}
		token[n] = 0;
		fflush(stdout);
		pid = fork();
		if (pid == 0) {
			alarm(5);
			do_request(fs, line[0], token);
			fflush(stdout);
			_exit(0);
		}
		waitpid(pid, &status, 0);
		if (pid < 0 || !WIFEXITED(status) || WEXITSTATUS(status)) {
			char m[40];
			snprintf(m, sizeof(m), "crash_signal_%d", WIFSIGNALED(status) ? WTERMSIG(status) : -1);
			lasterr[0] = 0;
			putchar('\n');
			result(0, '?', -1, m);
		}
		puts("E");
	}
	return 0;
}
