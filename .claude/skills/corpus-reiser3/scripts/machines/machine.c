/* The whole userspace of a throwaway machine (run-machine.sh): a freestanding static program, no libc, for i386 (Linux 2.2,
 * 2.4 and, as a 32-bit program, 2.6.20) and arm64. It runs /job.txt, one operation per line, words split on blanks, a word
 * that starts with '#' begins a comment, %XX is a byte. It stops at the first operation that fails, unless its line starts
 * with '?'. A job that ends with a volume mounted leaves it mounted; without `poweroff` the caches are synced first.
 *
 *   mount DEV DIR TYPE OPTS (DEV hda.., vda..; OPTS '-' or comma list) | remount DIR OPTS | umount DIR
 *   mkdir P | rmdir P | create P | rm P | rename OLD NEW | link OLD NEW | symlink TARGET P
 *   mknod P OCTALMODE MAJOR MINOR | chown P UID GID (no link followed) | chmod P OCTAL
 *   fill P BYTES CHAR | write P OFFSET BYTES CHAR | append P BYTES CHAR | pwrite P OFFSET CHAR | truncate P SIZE
 *   many DIR PREFIX COUNT | links FILE DIR PREFIX COUNT | rmodd DIR PREFIX COUNT
 *   fsync P | sync | poweroff (immediate reset, nothing synced)
 *   ls DIR | stat P | readlink P | cat P | catat P HIGHHEX LOWHEX BYTES
 *   setxattr P NAME TEXT | getxattr P NAME      (Linux 2.4 and later)
 *   sum P                  size and SHA-256 of the content
 *   walk DIR               the tree under DIR, a line per object:
 *       OK|ERR type mode uid gid nlink size mtime sha256|target|major:minor|-|errno path
 *
 * Every line of output starts with byte 2. It goes to the second serial port where there is one, else to the console.
 */
typedef unsigned long long u64;
typedef long long s64;
typedef unsigned int u32;
typedef unsigned short u16;

#if defined(__i386__)
static long sc(long n, long a, long b, long c, long d, long e)
{
	long r;
	__asm__ volatile("int $0x80" : "=a"(r) : "a"(n), "b"(a), "c"(b), "d"(c), "S"(d), "D"(e) : "memory");
	return r;
}
#define O_DIRECTORY 0200000
#define O_LARGEFILE 0100000
#elif defined(__aarch64__)
static long sc(long n, long a, long b, long c, long d, long e)
{
	register long x8 __asm__("x8") = n;
	register long x0 __asm__("x0") = a;
	register long x1 __asm__("x1") = b;
	register long x2 __asm__("x2") = c;
	register long x3 __asm__("x3") = d;
	register long x4 __asm__("x4") = e;
	__asm__ volatile("svc #0" : "+r"(x0) : "r"(x8), "r"(x1), "r"(x2), "r"(x3), "r"(x4) : "memory");
	return x0;
}
#define O_DIRECTORY 040000
#define O_LARGEFILE 0
#else
#error "i386 or arm64"
#endif

#define L(x) ((long)(x))
enum { O_RDONLY = 0, O_WRONLY = 1, O_CREAT = 0100, O_EXCL = 0200, O_APPEND = 02000 };
enum { ENOENT_ = 2, EIO_ = 5, E2BIG_ = 7, EINVAL_ = 22, EFBIG_ = 27, ENAMETOOLONG_ = 36, ENOSYS_ = 38, ELOOP_ = 40, EOVERFLOW_ = 75 };

void *memset(void *p, int c, __SIZE_TYPE__ n) { char *d = p; while (n--) *d++ = c; return p; }
void *memcpy(void *p, const void *q, __SIZE_TYPE__ n) { char *d = p; const char *s = q; while (n--) *d++ = *s++; return p; }

/* ---- system calls: one function each, so that the rest is the same on both machines */
#if defined(__i386__)
static long sys_open(const char *p, int f, int m) { return sc(5, L(p), f, m, 0, 0); }
static long sys_close(long fd) { return sc(6, fd, 0, 0, 0, 0); }
static long sys_read(long fd, void *b, long n) { return sc(3, fd, L(b), n, 0, 0); }
static long sys_write(long fd, const void *b, long n) { return sc(4, fd, L(b), n, 0, 0); }
static long sys_seek(long fd, u64 off, int whence, u64 *res) { u64 r = 0; long e = sc(140, fd, (u32)(off >> 32), (u32)off, L(&r), whence); if (res) *res = r; return e < 0 ? e : 0; }
static long sys_mount(const char *s, const char *d, const char *t, unsigned long f, const char *data) { return sc(21, L(s), L(d), L(t), f, L(data)); }
static long sys_umount(const char *d) { return sc(22, L(d), 0, 0, 0, 0); }
static long sys_mkdir(const char *p, int m) { return sc(39, L(p), m, 0, 0, 0); }
static long sys_rmdir(const char *p) { return sc(40, L(p), 0, 0, 0, 0); }
static long sys_unlink(const char *p) { return sc(10, L(p), 0, 0, 0, 0); }
static long sys_rename(const char *a, const char *b) { return sc(38, L(a), L(b), 0, 0, 0); }
static long sys_link(const char *a, const char *b) { return sc(9, L(a), L(b), 0, 0, 0); }
static long sys_symlink(const char *a, const char *b) { return sc(83, L(a), L(b), 0, 0, 0); }
static long sys_readlink(const char *p, char *b, long n) { return sc(85, L(p), L(b), n, 0, 0); }
static long sys_mknod(const char *p, int m, u32 ma, u32 mi) { return sc(14, L(p), m, (mi & 0xff) | ma << 8 | (mi & ~0xffu) << 12, 0, 0); }
static long sys_chmod(const char *p, int m) { return sc(15, L(p), m, 0, 0, 0); }
static long sys_lchown(const char *p, u32 u, u32 g) { long r = sc(198, L(p), u, g, 0, 0); return r == -ENOSYS_ ? sc(16, L(p), u, g, 0, 0) : r; }
static long sys_truncate(const char *p, u64 n)
{
	long r = sc(193, L(p), (u32)n, (u32)(n >> 32), 0, 0);
	if (r != -ENOSYS_) return r;
	return n > 0x7fffffff ? -EFBIG_ : sc(92, L(p), (u32)n, 0, 0, 0);
}
static long sys_fsync(long fd) { return sc(118, fd, 0, 0, 0, 0); }
static void sys_sync(void) { sc(36, 0, 0, 0, 0, 0); }
static void sys_umask(void) { sc(60, 0, 0, 0, 0, 0); }
static void sys_drain(long fd) { sc(54, fd, 0x5409, 1, 0, 0); }
static void sys_loglevel(int n) { sc(103, 8, 0, n, 0, 0); }
static void sys_uname(char *b) { sc(122, L(b), 0, 0, 0, 0); }
static void sys_reset(void) { sc(88, 0xfee1dead, 672274793, 0x01234567, 0, 0); for (;;) sc(29, 0, 0, 0, 0, 0); }
static long sys_setxattr(const char *p, const char *n, const void *v, long len) { return sc(226, L(p), L(n), L(v), len, 0); }
static long sys_getxattr(const char *p, const char *n, void *v, long len) { return sc(229, L(p), L(n), L(v), len, 0); }
#else
#define CWD (-100)
static long sys_open(const char *p, int f, int m) { return sc(56, CWD, L(p), f, m, 0); }
static long sys_close(long fd) { return sc(57, fd, 0, 0, 0, 0); }
static long sys_read(long fd, void *b, long n) { return sc(63, fd, L(b), n, 0, 0); }
static long sys_write(long fd, const void *b, long n) { return sc(64, fd, L(b), n, 0, 0); }
static long sys_seek(long fd, u64 off, int whence, u64 *res) { long r = sc(62, fd, off, whence, 0, 0); if (res) *res = r; return r < 0 ? r : 0; }
static long sys_mount(const char *s, const char *d, const char *t, unsigned long f, const char *data) { return sc(40, L(s), L(d), L(t), f, L(data)); }
static long sys_umount(const char *d) { return sc(39, L(d), 0, 0, 0, 0); }
static long sys_mkdir(const char *p, int m) { return sc(34, CWD, L(p), m, 0, 0); }
static long sys_rmdir(const char *p) { return sc(35, CWD, L(p), 0x200, 0, 0); }
static long sys_unlink(const char *p) { return sc(35, CWD, L(p), 0, 0, 0); }
static long sys_rename(const char *a, const char *b) { return sc(38, CWD, L(a), CWD, L(b), 0); }
static long sys_link(const char *a, const char *b) { return sc(37, CWD, L(a), CWD, L(b), 0); }
static long sys_symlink(const char *a, const char *b) { return sc(36, L(a), CWD, L(b), 0, 0); }
static long sys_readlink(const char *p, char *b, long n) { return sc(78, CWD, L(p), L(b), n, 0); }
static long sys_mknod(const char *p, int m, u32 ma, u32 mi) { return sc(33, CWD, L(p), m, (mi & 0xff) | ma << 8 | (mi & ~0xffu) << 12, 0); }
static long sys_chmod(const char *p, int m) { return sc(53, CWD, L(p), m, 0, 0); }
static long sys_lchown(const char *p, u32 u, u32 g) { return sc(54, CWD, L(p), u, g, 0x100); }
static long sys_truncate(const char *p, u64 n) { return sc(45, L(p), n, 0, 0, 0); }
static long sys_fsync(long fd) { return sc(82, fd, 0, 0, 0, 0); }
static void sys_sync(void) { sc(81, 0, 0, 0, 0, 0); }
static void sys_umask(void) { sc(166, 0, 0, 0, 0, 0); }
static void sys_drain(long fd) { sc(29, fd, 0x5409, 1, 0, 0); }
static void sys_loglevel(int n) { sc(116, 8, 0, n, 0, 0); }
static void sys_uname(char *b) { sc(160, L(b), 0, 0, 0, 0); }
static void sys_reset(void) { sc(142, 0xfee1dead, 672274793, 0x01234567, 0, 0); for (;;) sc(93, 0, 0, 0, 0, 0); }
static long sys_setxattr(const char *p, const char *n, const void *v, long len) { return sc(5, L(p), L(n), L(v), len, 0); }
static long sys_getxattr(const char *p, const char *n, void *v, long len) { return sc(8, L(p), L(n), L(v), len, 0); }
#endif

/* ---- stat (no link followed) and folder entries, the 64-bit calls first */
static int kernel64;
struct st { u64 ino, mode, nlink, uid, gid, rdev, size, blocks; s64 mtime; };
static long sys_lstat(const char *p, struct st *s)
{
	static unsigned char b[256];
	long r;
#define U32(o) (*(u32 *)(b + (o)))
#define U16(o) (*(u16 *)(b + (o)))
#define U64(o) (*(u64 *)(b + (o)))
	memset(b, 0, sizeof b);
#if defined(__i386__)
	r = sc(196, L(p), L(b), 0, 0, 0);
	if (r == 0) {
		s->ino = U64(88); s->mode = U32(16); s->nlink = U32(20); s->uid = U32(24); s->gid = U32(28); s->rdev = U64(32);
		s->size = U64(44); s->blocks = U64(56); s->mtime = kernel64 ? (s64)U32(72) : (int)U32(72);
		return 0;
	}
	if (r != -ENOSYS_) return r;
	r = sc(107, L(p), L(b), 0, 0, 0);	/* Linux 2.2: 16-bit ids, a 32-bit size */
	if (r == 0) {
		s->ino = U32(4); s->mode = U16(8); s->nlink = U16(10); s->uid = U16(12); s->gid = U16(14); s->rdev = U16(16);
		s->size = U32(20); s->blocks = U32(28); s->mtime = (int)U32(40);
	}
#else
	r = sc(79, CWD, L(p), L(b), 0x100, 0);
	if (r == 0) {
		s->ino = U64(8); s->mode = U32(16); s->nlink = U32(20); s->uid = U32(24); s->gid = U32(28); s->rdev = U64(32);
		s->size = U64(48); s->blocks = U64(64); s->mtime = (s64)U64(88);
	}
#endif
	return r;
}
static u32 dev_major(u64 d) { return (d >> 8) & 0xfff; }
static u32 dev_minor(u64 d) { return (d & 0xff) | ((d >> 12) & 0xfff00); }

static int old_dirents;		/* which call filled the buffer */
static long sys_getdents(long fd, void *b, long n)
{
#if defined(__i386__)
	long r = old_dirents ? -ENOSYS_ : sc(220, fd, L(b), n, 0, 0);
	if (r == -ENOSYS_) { old_dirents = 1; r = sc(141, fd, L(b), n, 0, 0); }
	return r;
#else
	return sc(61, fd, L(b), n, 0, 0);
#endif
}
/* the entry at P: its record length, name and inode number */
static int entry(const char *p, const char **name, u64 *ino)
{
	if (old_dirents) { *ino = *(const u32 *)p; *name = p + 10; return *(const u16 *)(p + 8); }
	*ino = *(const u64 *)p; *name = p + 19; return *(const u16 *)(p + 16);
}

/* ---- output */
static long ofd = 1;
struct sha { u32 h[8]; u64 n; unsigned char b[64]; };
static struct sha wsum;	/* of walk's lines, so that the host sees one that was lost or cut */
static int walking;
static u64 walked;
static void sha_add(struct sha *s, const void *data, long n);
static char obuf[32768];
static int on;
static void flush(void)
{
	const char *s = obuf;
	while (on > 0) { long w = sys_write(ofd, s, on); if (w <= 0) break; s += w; on -= w; }
	on = 0;
	sys_drain(ofd);
}
static void outc(char c)
{
	static int at_start = 1;
	if (on >= (int)sizeof obuf - 2) { const char *s = obuf; while (on > 0) { long w = sys_write(ofd, s, on); if (w <= 0) break; s += w; on -= w; } on = 0; }
	if (at_start) obuf[on++] = 2;
	obuf[on++] = c;
	if (walking) { sha_add(&wsum, &c, 1); walked += c == '\n'; }
	at_start = c == '\n';
	if (at_start) flush();
}
static void out(const char *s) { while (*s) outc(*s++); }

static u64 div10(u64 v, u32 *rem)
{
	u64 q = 0;
	u32 r = 0;
	int i;
	if (!(v >> 32)) { *rem = (u32)v % 10; return (u32)v / 10; }
	for (i = 63; i >= 0; i--) {
		r = r * 2 + (u32)((v >> i) & 1);
		if (r >= 10) { r -= 10; q |= 1ULL << i; }
	}
	*rem = r;
	return q;
}
static char *dec(u64 v, char *end)	/* the digits before END, which gets a 0 */
{
	u32 r;
	*end = 0;
	do { v = div10(v, &r); *--end = '0' + r; } while (v);
	return end;
}
static void num(u64 v) { char b[24]; out(dec(v, b + 23)); }
static void snum(s64 v) { if (v < 0) { outc('-'); v = -v; } num(v); }
static void oct(u32 v) { char b[16], *p = b + 15; *p = 0; do *--p = '0' + (v & 7); while (v >>= 3); out(p); }
static const char HEX[] = "0123456789abcdef";
/* %XX, as a job writes it */
static void esc(const char *s, long n)
{
	long i;
	for (i = 0; i < n; i++) {
		unsigned char c = s[i];
		if (c > 32 && c < 127 && c != '%') outc(c);
		else { outc('%'); outc(HEX[c >> 4]); outc(HEX[c & 15]); }
	}
}
/* \xNN, for walk */
static void xesc(const char *s, long n)
{
	long i;
	for (i = 0; i < n; i++) {
		unsigned char c = s[i];
		if (c > 32 && c < 127 && c != '\\') outc(c);
		else { outc('\\'); outc('x'); outc(HEX[c >> 4]); outc(HEX[c & 15]); }
	}
}

static int len(const char *s) { int n = 0; while (s[n]) n++; return n; }
static int eq(const char *a, const char *b) { while (*a && *a == *b) a++, b++; return *a == *b; }
static u64 parse(const char *s)
{
	u64 v = 0;
	int neg = *s == '-';
	if (neg) s++;
	while (*s >= '0' && *s <= '9') v = v * 10 + (*s++ - '0');
	return neg ? -v : v;
}
static u32 poct(const char *s) { u32 v = 0; while (*s) v = v * 8 + *s++ - '0'; return v; }

/* ---- SHA-256 */
static const u32 K[64] = {
	0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
	0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
	0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
	0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2 };
#define ROR(x, n) ((x) >> (n) | (x) << (32 - (n)))
static void sha_block(struct sha *s, const unsigned char *p)
{
	u32 w[64], a, b, c, d, e, f, g, h;
	int i;
	for (i = 0; i < 16; i++) w[i] = __builtin_bswap32(*(const u32 *)(p + 4 * i));
	for (; i < 64; i++)
		w[i] = w[i - 16] + (ROR(w[i - 15], 7) ^ ROR(w[i - 15], 18) ^ (w[i - 15] >> 3)) + w[i - 7] + (ROR(w[i - 2], 17) ^ ROR(w[i - 2], 19) ^ (w[i - 2] >> 10));
	a = s->h[0]; b = s->h[1]; c = s->h[2]; d = s->h[3]; e = s->h[4]; f = s->h[5]; g = s->h[6]; h = s->h[7];
#define R(a, b, c, d, e, f, g, h, i) do { \
	u32 t = h + (ROR(e, 6) ^ ROR(e, 11) ^ ROR(e, 25)) + ((e & f) ^ (~e & g)) + K[i] + w[i]; \
	d += t; h = t + (ROR(a, 2) ^ ROR(a, 13) ^ ROR(a, 22)) + ((a & b) ^ (a & c) ^ (b & c)); } while (0)
	for (i = 0; i < 64; i += 8) {
		R(a, b, c, d, e, f, g, h, i); R(h, a, b, c, d, e, f, g, i + 1); R(g, h, a, b, c, d, e, f, i + 2); R(f, g, h, a, b, c, d, e, i + 3);
		R(e, f, g, h, a, b, c, d, i + 4); R(d, e, f, g, h, a, b, c, i + 5); R(c, d, e, f, g, h, a, b, i + 6); R(b, c, d, e, f, g, h, a, i + 7);
	}
	s->h[0] += a; s->h[1] += b; s->h[2] += c; s->h[3] += d; s->h[4] += e; s->h[5] += f; s->h[6] += g; s->h[7] += h;
}
static void sha_init(struct sha *s)
{
	static const u32 h[8] = { 0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19 };
	int i;
	for (i = 0; i < 8; i++) s->h[i] = h[i];
	s->n = 0;
}
static void sha_add(struct sha *s, const void *data, long n)
{
	const unsigned char *p = data;
	u32 have = s->n & 63;
	s->n += n;
	if (have) {
		while (have < 64 && n) s->b[have++] = *p++, n--;
		if (have < 64) return;
		sha_block(s, s->b);
	}
	for (; n >= 64; p += 64, n -= 64) sha_block(s, p);
	if (n) memcpy(s->b, p, n);
}
static void sha_end(struct sha *s, char *hex)
{
	u64 bits = s->n * 8;
	unsigned char pad = 0x80, z = 0, l[8];
	int i;
	sha_add(s, &pad, 1);
	while ((s->n & 63) != 56) sha_add(s, &z, 1);
	for (i = 0; i < 8; i++) l[i] = bits >> (56 - 8 * i);
	sha_add(s, l, 8);
	for (i = 0; i < 64; i++) hex[i] = HEX[(s->h[i / 8] >> (28 - 4 * (i % 8))) & 15];
	hex[64] = 0;
}

/* ---- operations */
static char buf[65536] __attribute__((aligned(8)));

/* size and digest of a file; 0, or -errno (0 with *got != *size: it ended early) */
static long digest(const char *path, u64 *size, u64 *got, char *hex)
{
	struct sha s;
	long fd, n;
	*size = *got = 0;
	sha_init(&s);
	fd = sys_open(path, O_RDONLY | O_LARGEFILE, 0);
	if (fd < 0) return fd;
	if ((n = sys_seek(fd, 0, 2, size)) < 0 || (n = sys_seek(fd, 0, 0, 0)) < 0) { sys_close(fd); return n; }
	while ((n = sys_read(fd, buf, sizeof buf)) > 0) { sha_add(&s, buf, n); *got += n; }
	sys_close(fd);
	sha_end(&s, hex);
	return n;
}

/* open, write N bytes of C at OFF (use_off), close; 0 or -errno */
static long put(const char *path, int flags, int use_off, u64 off, u64 n, char c, int sync_it)
{
	long fd, r = 0, w;
	memset(buf, c, sizeof buf);
	fd = sys_open(path, O_WRONLY | O_LARGEFILE | flags, 0644);
	if (fd < 0) return fd;
	if (use_off && (w = sys_seek(fd, off, 0, 0)) < 0) r = w;
	while (!r && n > 0) {
		w = sys_write(fd, buf, n < sizeof buf ? (long)n : (long)sizeof buf);
		if (w <= 0) r = w ? w : -EIO_; else n -= w;
	}
	if (!r && sync_it) r = sys_fsync(fd);
	w = sys_close(fd);
	return r ? r : w;
}

static long do_mount(const char *dev, const char *dir, const char *type, const char *opts, unsigned long extra)
{
	static char data[4096];
	static char word[1024];
	unsigned long flags = 0xC0ED0000UL | extra;	/* MS_MGC_VAL: 2.2 ignores flags and data without it */
	int n = 0, i;
	data[0] = 0;
	while (*opts && !eq(opts, "-")) {
		for (i = 0; *opts && *opts != ',' && i < 1023; i++) word[i] = *opts++;
		if (*opts && *opts != ',') return -E2BIG_;
		word[i] = 0;
		if (*opts == ',') opts++;
		if (eq(word, "ro")) flags |= 1;
		else if (!eq(word, "rw")) {
			if (n + i >= 4000) return -E2BIG_;
			 if (n) data[n++] = ',';
			 memcpy(data + n, word, i + 1);
			 n += i;
		}
	}
	return sys_mount(dev, dir, type, flags, data);
}

#define PATHMAX 8192
#define ARENA (48 << 20)
static char arena[ARENA];	/* the names of the folders being read, a stack */
static char dents[65536] __attribute__((aligned(8)));

/* DIR + "/" + NAME into OUT; 0 when it does not fit */
static int join(char *o, const char *dir, const char *name)
{
	int n = len(dir), m = len(name);
	if (n + m + 2 > PATHMAX) return 0;
	memcpy(o, dir, n);
	o[n++] = '/';
	memcpy(o + n, name, m + 1);
	return 1;
}

static long do_ls(const char *dir)
{
	static char path[PATHMAX];
	long fd = sys_open(dir, O_RDONLY | O_DIRECTORY, 0), n, o, tot = 0, r;
	struct st s;
	if (fd < 0) return fd;
	while ((n = sys_getdents(fd, dents, sizeof dents)) > 0)
		for (o = 0; o < n;) {
			const char *nm;
			u64 ino;
			int rl = entry(dents + o, &nm, &ino), nl = len(nm);
			out("  ent len="); num(nl); out(" dino="); num(ino); out(" \""); esc(nm, nl); out("\"");
			if (!(nm[0] == '.' && (nl == 1 || (nl == 2 && nm[1] == '.')))) {
				r = join(path, dir, nm) ? sys_lstat(path, &s) : -ENAMETOOLONG_;
				if (r < 0) { out(" STAT-ERR "); num(-r); }
				else { out(" ino="); num(s.ino); out(" mode="); oct(s.mode); out(" nlink="); num(s.nlink); out(" size="); num(s.size); }
			}
			out("\n");
			tot++;
			o += rl;
			if (tot >= 200000) { n = -EOVERFLOW_; goto done; }
		}
done:
	sys_close(fd);
	out("  entries: "); num(tot); out("\n");
	return n;
}

static long do_stat(const char *p)
{
	struct st s;
	long r = sys_lstat(p, &s);
	if (r) return r;
	out("  ino="); num(s.ino); out(" mode="); oct(s.mode); out(" nlink="); num(s.nlink); out(" uid="); num(s.uid); out(" gid="); num(s.gid);
	out(" rdev="); num(s.rdev); out(" size="); num(s.size); out(" blocks="); num(s.blocks); out(" mtime="); snum(s.mtime); out("\n");
	return 0;
}

/* read at OFF, WANT bytes (all with whole); prints runs of equal bytes as offset:length:byte */
static long do_cat(const char *p, u64 pos, u64 want, int whole)
{
	long fd = sys_open(p, O_RDONLY | O_LARGEFILE, 0), n = 0, i, runs = 0;
	u64 start = pos;
	int cur = -1;
	if (fd < 0) return fd;
	if (pos && (n = sys_seek(fd, pos, 0, 0)) < 0) { sys_close(fd); return n; }
	out("  runs:");
	while ((whole || want) && (n = sys_read(fd, buf, !whole && want < sizeof buf ? (long)want : (long)sizeof buf)) > 0) {
		for (i = 0; i < n; i++, pos++) {
			unsigned char c = buf[i];
			if (c != cur) {
				if (cur >= 0 && runs++ < 60) { char x = cur; out(" "); num(start); out(":"); num(pos - start); out(":"); esc(&x, 1); }
				start = pos;
				cur = c;
			}
		}
		if (!whole) want -= n;
	}
	if (cur >= 0) { char x = cur; out(" "); num(start); out(":"); num(pos - start); out(":"); esc(&x, 1); }
	out(" end="); num(pos); out(" read="); snum(n < 0 ? n : 0); out("\n");
	sys_close(fd);
	return n < 0 ? n : 0;
}

/* ---- walk */
static char wpath[PATHMAX];
static int rootlen;

static const char *kind(u32 mode)
{
	switch (mode & 0170000) {
	case 0100000: return "file";
	case 0040000: return "dir";
	case 0120000: return "symlink";
	case 0020000: return "char";
	case 0060000: return "block";
	case 0010000: return "fifo";
	case 0140000: return "socket";
	}
	return "other";
}
static void relpath(void)
{
	if (!wpath[rootlen]) out("/"); else xesc(wpath + rootlen, len(wpath + rootlen));
	out("\n");
}
static void head(const char *tag, const struct st *s)
{
	out(tag); out(" ");
	if (!s) { out("other - - - - - - "); return; }
	out(kind(s->mode)); out(" "); oct(s->mode & 07777); out(" "); num(s->uid); out(" "); num(s->gid); out(" ");
	num(s->nlink); out(" "); num(s->size); out(" "); snum(s->mtime); out(" ");
}
static void err_line(const struct st *s, long e) { head("ERR", s); num(-e); out(" "); relpath(); }

/* the names of the folder wpath onto the arena at *top; how many, and *err */
static long read_dir(long *top, long *err)
{
	long fd = sys_open(wpath, O_RDONLY | O_DIRECTORY, 0), n, o, count = 0, seen = 0;
	*err = 0;
	if (fd < 0) { *err = fd; return 0; }
	while ((n = sys_getdents(fd, dents, sizeof dents)) > 0)
		for (o = 0; o < n;) {
			const char *nm;
			u64 ino;
			int rl = entry(dents + o, &nm, &ino), nl = len(nm);
			o += rl;
			if (++seen > 200000) { *err = -EOVERFLOW_; goto done; }
			if (nm[0] == '.' && (nl == 1 || (nl == 2 && nm[1] == '.'))) continue;
			if (*top + nl + 1 > ARENA) { *err = -E2BIG_; goto done; }
			memcpy(arena + *top, nm, nl + 1);
			*top += nl + 1;
			count++;
		}
	if (n < 0) *err = n;
done:
	sys_close(fd);
	return count;
}

static void walk(long top, int plen, int depth)
{
	struct st s;
	long r = sys_lstat(wpath, &s), count, err, at, end;
	if (r) { err_line(0, r); return; }
	switch (s.mode & 0170000) {
	case 0100000: {
		u64 size, got;
		char hex[65];
		r = digest(wpath, &size, &got, hex);
		if (size > s.size || (r == 0 && got == size)) s.size = size;	/* 2.2's stat holds 32 bits of it */
		if (r || got != s.size) { err_line(&s, r); return; }	/* errno 0: the content ended before the size */
		head("OK", &s); out(hex); out(" "); relpath();
		return;
	}
	case 0120000: {
		static char target[65536];
		r = sys_readlink(wpath, target, sizeof target);
		if (r == sizeof target) r = -ENAMETOOLONG_;	/* cut short */
		if (r < 0) { err_line(&s, r); return; }
		head("OK", &s); xesc(target, r); out(" "); relpath();
		return;
	}
	case 0020000:
	case 0060000:
		head("OK", &s); num(dev_major(s.rdev)); out(":"); num(dev_minor(s.rdev)); out(" "); relpath();
		return;
	case 0040000:
		break;
	default:
		head("OK", &s); out("- "); relpath();
		return;
	}
	if (depth >= 40) { err_line(&s, -ELOOP_); return; }
	end = top;
	count = read_dir(&end, &err);
	if (err) err_line(&s, err); else { head("OK", &s); out("- "); relpath(); }
	for (at = top; count > 0; count--) {
		int nl = len(arena + at);
		int bad = !nl, k;
		for (k = 0; k < nl; k++) bad |= arena[at + k] == '/';
		if (bad || plen + nl + 2 > PATHMAX) { head("ERR", 0); num(bad ? EINVAL_ : ENAMETOOLONG_); out(" "); xesc(wpath + rootlen, len(wpath + rootlen)); out("/"); xesc(arena + at, nl); out("\n"); }
		else {
			wpath[plen] = '/';
			memcpy(wpath + plen + 1, arena + at, nl + 1);
			walk(end, plen + 1 + nl, depth + 1);
			wpath[plen] = 0;
		}
		at += nl + 1;
	}
}

static long do_walk(const char *dir)
{
	struct st s;
	int n = len(dir);
	long r;
	while (n > 1 && dir[n - 1] == '/') n--;
	if (n >= PATHMAX - 1) return -ENAMETOOLONG_;
	memcpy(wpath, dir, n);
	wpath[n] = 0;
	if ((r = sys_lstat(wpath, &s))) return r;
	rootlen = n;
	sha_init(&wsum);
	walked = 0;
	walking = 1;
	walk(0, n, 0);
	walking = 0;
	{
		char hex[65];
		sha_end(&wsum, hex);
		out("@walked\t"); num(walked); out("\t"); out(hex); out("\n");
	}
	return 0;
}

/* DIR/PREFIX<i> */
static int numbered(char *path, const char *dir, const char *prefix, u64 i)
{
	char d[24], *p = dec(i, d + 23);
	static char name[PATHMAX];
	int m = len(prefix);
	if (m + 24 > PATHMAX) return 0;
	memcpy(name, prefix, m);
	memcpy(name + m, p, len(p) + 1);
	return join(path, dir, name);
}

#define OP(name, n) (eq(v[0], name) && argc == (n) + 1)
#define N(i) parse(v[i])

static long run(int argc, char **v)
{
	static char path[PATHMAX], dev[PATHMAX];
	long r, fd;
	u64 i;

	if (OP("mount", 4)) {
		if (v[1][0] == '/') { if (len(v[1]) >= PATHMAX) return -ENAMETOOLONG_; memcpy(dev, v[1], len(v[1]) + 1); } else if (!join(dev, "/dev", v[1])) return -ENAMETOOLONG_;
		sys_mkdir(v[2], 0755);
		return do_mount(dev, v[2], v[3], v[4], 0);
	}
	if (OP("remount", 2)) return do_mount("none", v[1], "none", v[2], 32);
	if (OP("umount", 1)) return sys_umount(v[1]);
	if (OP("mkdir", 1)) return sys_mkdir(v[1], 0755);
	if (OP("rmdir", 1)) return sys_rmdir(v[1]);
	if (OP("create", 1)) return put(v[1], O_CREAT | O_EXCL, 0, 0, 0, 0, 0);
	if (OP("rm", 1)) return sys_unlink(v[1]);
	if (OP("rename", 2)) return sys_rename(v[1], v[2]);
	if (OP("link", 2)) return sys_link(v[1], v[2]);
	if (OP("symlink", 2)) return sys_symlink(v[1], v[2]);
	if (OP("mknod", 4)) return sys_mknod(v[1], poct(v[2]), N(3), N(4));
	if (OP("chown", 3)) return sys_lchown(v[1], N(2), N(3));
	if (OP("chmod", 2)) return sys_chmod(v[1], poct(v[2]));
	if (OP("fill", 3)) return put(v[1], O_CREAT | O_EXCL, 0, 0, N(2), v[3][0], 1);
	if (OP("write", 4)) return put(v[1], O_CREAT, 1, N(2), N(3), v[4][0], 0);
	if (OP("append", 3)) return put(v[1], O_CREAT | O_APPEND, 0, 0, N(2), v[3][0], 0);
	if (OP("pwrite", 3)) return put(v[1], O_CREAT, 1, N(2), 1, v[3][0], 0);
	if (OP("truncate", 2)) return sys_truncate(v[1], N(2));
	if (OP("many", 3)) {
		for (i = 0; i < N(3); i++) {
			if (!numbered(path, v[1], v[2], i)) return -ENAMETOOLONG_;
			if ((r = put(path, O_CREAT, 0, 0, 0, 0, 0))) return r;
		}
		return 0;
	}
	if (OP("links", 4)) {
		for (i = 0; i < N(4); i++) {
			if (!numbered(path, v[2], v[3], i)) return -ENAMETOOLONG_;
			if ((r = sys_link(v[1], path))) { out("  links made: "); num(i); out("\n"); return r; }
		}
		return 0;
	}
	if (OP("rmodd", 3)) {	/* unlink DIR/PREFIX<n> for odd n below COUNT */
		for (i = 1; i < N(3); i += 2) {
			if (!numbered(path, v[1], v[2], i)) return -ENAMETOOLONG_;
			if ((r = sys_unlink(path))) return r;
		}
		return 0;
	}
	if (OP("fsync", 1)) { if ((fd = sys_open(v[1], O_RDONLY | O_LARGEFILE, 0)) < 0) return fd; r = sys_fsync(fd); sys_close(fd); return r; }
	if (OP("sync", 0)) { sys_sync(); return 0; }
	if (OP("ls", 1)) return do_ls(v[1]);
	if (OP("stat", 1)) return do_stat(v[1]);
	if (OP("cat", 1)) return do_cat(v[1], 0, 0, 1);
	if (OP("catat", 4)) {
		u64 pos = 0;
		const char *s;
		int k;
		for (k = 2; k <= 3; k++) {
			u32 h = 0;
			for (s = v[k]; *s; s++) h = h << 4 | (*s <= '9' ? *s - '0' : (*s | 32) - 'a' + 10);
			pos = pos << 32 | h;
		}
		return do_cat(v[1], pos, N(4), 0);
	}
	if (OP("readlink", 1)) { r = sys_readlink(v[1], buf, sizeof buf); if (r >= 0) { out("  link len="); num(r); out(" "); esc(buf, r); out("\n"); } return r < 0 ? r : 0; }
	if (OP("setxattr", 3)) return sys_setxattr(v[1], v[2], v[3], len(v[3]));
	if (OP("getxattr", 2)) { r = sys_getxattr(v[1], v[2], buf, sizeof buf); if (r >= 0) { out("  value len="); num(r); out(" "); esc(buf, r); out("\n"); } return r < 0 ? r : 0; }
	if (OP("sum", 1)) {
		u64 size, got;
		char hex[65];
		r = digest(v[1], &size, &got, hex);
		if (!r && got != size) r = -EIO_;
		if (r) { out("  size="); num(size); out(" read="); num(got); out("\n"); return r; }
		out("  size="); num(size); out(" sha256="); out(hex); out("\n");
		return 0;
	}
	if (OP("walk", 1)) return do_walk(v[1]);
	return -EINVAL_;	/* no such operation, or the wrong number of words */
}

static int hexval(char c) { return c <= '9' ? c - '0' : (c | 32) - 'a' + 10; }
static void unescape(char *s)
{
	char *d = s;
	while (*s)
		if (*s == '%' && s[1] && s[2]) { *d++ = hexval(s[1]) << 4 | hexval(s[2]); s += 3; } else *d++ = *s++;
	*d = 0;
}

static void line_out(const char *tag, u64 n, int soft, int argc, char **v)
{
	int i;
	out(tag); out("\t"); num(n); out("\t"); if (soft) out("?"); esc(v[0], len(v[0])); out("\t");
	for (i = 1; i < argc; i++) { if (i > 1) out(" "); esc(v[i], len(v[i])); }
}

static void init(void)
{
	static char job[1 << 20], uts[400];
	char *p = job, *v[16], *q;
	long fd, n, got = 0, failed = 0, cut = 0, r;
	u64 lineno = 0;

#if defined(__aarch64__)
	sys_mount("devtmpfs", "/dev", "devtmpfs", 0xC0ED0000UL, 0);
	{	/* this kernel has no clock driver: run-machine.sh passes the time in /time */
		long ts[2] = { 0, 0 };
		fd = sys_open("/time", O_RDONLY, 0);
		if (fd >= 0 && sys_read(fd, job, 30) > 0) {
			ts[0] = parse(job);
			sc(112, 0, L(ts), 0, 0, 0);	/* clock_settime */
			memset(job, 0, 32);
		}
		sys_close(fd);
	}
#endif
	fd = sys_open("/dev/ttyS1", O_WRONLY, 0);
	if (fd >= 0) ofd = fd;
	sys_mount("proc", "/proc", "proc", 0xC0ED0000UL, 0);
	sys_loglevel(8);	/* every kernel message onto the console, so that a machine that hangs or dies has said it */
	sys_umask();
	sys_uname(uts);
	kernel64 = eq(uts + 260, "x86_64");
	out("@version\t"); out(uts + 130); out("\n");
	fd = sys_open("/job.txt", O_RDONLY, 0);
	while (fd >= 0 && (n = sys_read(fd, job + got, sizeof job - 1 - got)) > 0) got += n;
	if (fd < 0) { out("@result\t0\t-\t-\t2\n"); failed = 1; }
	job[got] = 0;
	if (got >= (long)sizeof job - 1) { out("@result\t0\t-\t-\t7\n"); failed = 1; }
	while (!failed && *p) {
		int argc = 0, soft;
		char *eol = p;
		while (*eol && *eol != '\n') eol++;
		if (*eol) *eol++ = 0;
		lineno++;
		for (q = p; argc < 16;) {
			while (*q == ' ' || *q == '\t' || *q == '\r') *q++ = 0;
			if (!*q || *q == '#') break;
			v[argc++] = q;
			while (*q && *q != ' ' && *q != '\t' && *q != '\r') q++;
		}
		p = eol;
		if (!argc) continue;
		soft = v[0][0] == '?';
		if (soft) {
			v[0]++;
			if (!*v[0]) { for (n = 1; n < argc; n++) v[n - 1] = v[n]; if (!--argc) continue; }
		}
		for (n = 1; n < argc; n++) unescape(v[n]);
		line_out("@start", lineno, soft, argc, v); out("\n");
		if (OP("poweroff", 0)) { line_out("@result", lineno, soft, argc, v); out("\t0\n"); cut = 1; break; }
		r = argc > 15 ? -E2BIG_ : run(argc, v);
		line_out("@result", lineno, soft, argc, v); out("\t"); num(r < 0 ? -r : 0); out("\n");
		if (r < 0 && !soft) failed = 1;
	}
	if (!cut) sys_sync();
	out("@exit\t"); num(failed); out("\n");
	sys_reset();
}

void _start(void) { init(); }
