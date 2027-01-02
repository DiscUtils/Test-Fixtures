/* Helper of grub-legacy-read.py around the unchanged fsys_reiserfs.c of GRUB 0.97.
 * Freestanding i386 (no 32-bit libc is installed): raw system calls. One child per request.
 * The protocol is described in outside_common.py.
 *
 * Limits of the reader: symlinks in the middle of a path are followed (at most 5); the object
 * itself, when a symlink, is reported as l with the target that the source read. Paths are
 * passed whole: isspace() below is always false, where GRUB ends a file name at a space.
 * Names are cut at a NUL byte. No label, uuid or attributes. */
#include "shared.h"

int reiserfs_mount (void);
int reiserfs_read (char *buf, int len);
int reiserfs_dir (char *dirname);

#define MAX_FILE (64 << 20)
#define CACHE_SIZE (24 * 1024)		/* where fsys_reiserfs.c puts its INFO */

char h_fsys_buf[FSYS_BUFLEN] __attribute__ ((aligned (4096)));
int errnum, filepos, filemax, part_length, print_possibilities;
void (*disk_read_hook) (int, int, int);
void (*disk_read_func) (int, int, int);

static int image;
static char content[MAX_FILE + 16];
static char token[70000], target[4096];
static char *link_at;
static int link_len, link_seen;

static int sys (int n, int a, int b, int c, int d, int e)
{
  int r;
  __asm__ volatile ("int $0x80" : "=a" (r)
		    : "a" (n), "b" (a), "c" (b), "d" (c), "S" (d), "D" (e) : "memory");
  return r;
}
#define sys_exit(c) sys (1, c, 0, 0, 0, 0)

/* ---- what the source asks of GRUB ---- */

static void copy (char *to, const char *from, size_t n)
{
  while (n--)
    *to++ = *from++;
}

/* keeps the symlink target as the source reads it into its buffer */
static void note_target (const char *to, const char *from, int n)
{
  if (link_at && to >= link_at && to + n <= link_at + link_len)
    copy (target + (to - link_at), from, n);
}

void *h_memcpy (void *to, const void *from, size_t len)
{
  note_target (to, from, len);
  copy (to, from, len);
  return to;
}

void *memset (void *start, int c, size_t len)
{
  char *p = start;
  while (len--)
    *p++ = c;
  return start;
}

/* only called when reiserfs_dir follows a symlink; len - 1 is what is left of the path */
void *grub_memmove (void *to, const void *from, int len)
{
  char *d = to;
  const char *s = from;
  void *ret = to;

  if (len == 1 && !link_seen && filemax >= 0 && filemax < (int) sizeof (target))
    {
      link_seen = 1;
      link_len = filemax;
      link_at = d - filemax;
    }
  if (d < s)
    while (len--)
      *d++ = *s++;
  else
    while (len--)
      d[len] = s[len];
  return ret;
}

int substring (const char *s1, const char *s2)
{
  while (*s1 == *s2)
    {
      if (!*(s1++))
	return 0;
      s2++;
    }
  return *s1 ? 1 : -1;
}

int isspace (int c)
{
  return 0;
}

int printf (const char *format, ...)
{
  return 0;
}

int devread (int sector, int byte_offset, int byte_len, char *buf)
{
  unsigned long long at;
  int done = 0;

  sector += byte_offset >> SECTOR_BITS;
  byte_offset &= SECTOR_SIZE - 1;
  if (sector < 0 || byte_len < 0
      || sector + ((byte_offset + byte_len - 1) >> SECTOR_BITS) >= part_length)
    {
      errnum = ERR_OUTSIDE;
      return 0;
    }
  at = ((unsigned long long) sector << SECTOR_BITS) + byte_offset;
  while (done < byte_len)
    {
      int r = sys (180, image, (int) (buf + done), byte_len - done,
		   (int) (at + done), (int) ((at + done) >> 32));
      if (r <= 0)
	{
	  errnum = ERR_OUTSIDE;
	  return 0;
	}
      done += r;
    }
  note_target (buf, buf, byte_len);
  return 1;
}

/* ---- output ---- */

static char obuf[8192];
static int olen;

static void out_raw (const char *p, int n)
{
  while (n > 0)
    {
      int r = sys (4, 1, (int) p, n, 0, 0);
      if (r <= 0)
	sys_exit (2);
      p += r;
      n -= r;
    }
}

static void flush (void)
{
  out_raw (obuf, olen);
  olen = 0;
}

static void putch (char c)
{
  if (olen == sizeof (obuf))
    flush ();
  obuf[olen++] = c;
}

static void puts_ (const char *s)
{
  while (*s)
    putch (*s++);
}

static void putnum (unsigned int v)
{
  char d[12];
  int n = 0;
  do
    d[n++] = '0' + v % 10;
  while (v /= 10);
  while (n)
    putch (d[--n]);
}

static void puthex (const char *p, int n)
{
  if (!n)
    putch ('-');
  while (n-- > 0)
    {
      putch ("0123456789abcdef"[(*p >> 4) & 15]);
      putch ("0123456789abcdef"[*p & 15]);
      p++;
    }
}

static int length (const char *s)
{
  int n = 0;
  while (s[n])
    n++;
  return n;
}

static void result (int ok, char type, int size, const char *err)
{
  puts_ ("R ");
  putch (ok ? '1' : '0');
  putch (' ');
  putch (type);
  putch (' ');
  if (size < 0)
    putch ('-');
  else
    putnum (size);
  putch (' ');
  if (ok)
    putch ('-');
  else
    puthex (err, length (err));
  putch ('\n');
}

static void fail (char type, int size, const char *what)
{
  char m[80];
  int n = length (what), e = errnum, d = 100;

  copy (m, what, n);
  if (e)
    {
      copy (m + n, "_errnum_", 8);
      n += 8;
      for (; d; d /= 10)
	if (e >= d || d == 1)
	  m[n++] = '0' + e / d % 10;
    }
  m[n] = 0;
  result (0, type, size, m);
}

static int listed;

/* the listing: reiserfs_dir calls this for every visible entry */
void print_a_completion (char *name)
{
  int n = length (name);
  int dl = length (token);
  static char child[70000];

  if (dl + n + 2 > (int) sizeof (child) || ++listed > 1000000)
    sys_exit (3);
  copy (child, token, dl);
  copy (child + dl, name, n);
  puts_ ("N ");
  puthex (name, n);
  putch (' ');
  puthex (child, dl + n);
  putch ('\n');
}

/* ---- requests ---- */

/* the mode of the stat data that the source looked at last (INFO->current_item) */
static int last_mode (void)
{
  char **info = (char **) (h_fsys_buf + CACHE_SIZE);
  return *(unsigned short *) info[1];
}

static void do_list (int len)
{
  /* a trailing slash makes reiserfs_dir list the folder */
  if (!len || token[len - 1] != '/')
    token[len++] = '/';
  token[len] = 0;
  print_possibilities = 1;
  errnum = 0;
  if (reiserfs_dir (token) && print_possibilities < 0 && !errnum)
    result (1, 'd', -1, "");
  else
    fail ('d', -1, "not_listed");
}

static void do_read (void)
{
  int ok, done = 0, size;

  print_possibilities = 0;
  errnum = 0;
  ok = reiserfs_dir (token);
  if (link_seen)
    {
      puts_ ("D ");
      putnum (link_len);
      putch ('\n');
      flush ();
      out_raw (target, link_len);
      result (1, 'l', link_len, "");
      return;
    }
  if (!ok)
    {
      if (errnum == ERR_BAD_FILETYPE)
	{
	  int m = last_mode () & 0170000;
	  char t = m == 0040000 ? 'd' : m == 0020000 ? 'c' : m == 0060000 ? 'b'
	    : m == 0010000 ? 'p' : m == 0140000 ? 's' : 0;
	  if (t)
	    {
	      result (1, t, -1, "");
	      return;
	    }
	}
      fail ('?', -1, "not_opened");
      return;
    }
  size = filemax;
  if (size < 0 || size > MAX_FILE)
    {
      fail ('f', -1, "too_large");
      return;
    }
  while (done < size)
    {
      /* whole file in one call, as GRUB's grub_read does */
      int r = reiserfs_read (content + done, size - done);
      if (r <= 0 || errnum)
	break;
      done += r;
    }
  if (done != size || errnum)
    {
      fail ('f', size, "short_read");
      return;
    }
  puts_ ("D ");
  putnum (size);
  putch ('\n');
  flush ();
  out_raw (content, size);
  result (1, 'f', size, "");
}

static int getch (void)
{
  static unsigned char in[4096];
  static int have, pos;

  if (pos == have)
    {
      have = sys (3, 0, (int) in, sizeof (in), 0, 0);
      pos = 0;
      if (have <= 0)
	return -1;
    }
  return in[pos++];
}

static int nibble (int c)
{
  return c <= '9' ? c - '0' : c - 'a' + 10;
}

static int run (int argc, char **argv)
{
  int bytes, cmd;
  unsigned long long end[1];
  static const char version[] = "0.97";

  if (argc != 2)
    return 64;
  sys (27, 60, 0, 0, 0, 0);	/* alarm */
  image = sys (5, (int) argv[1], 0, 0, 0, 0);
  /* _llseek to the end for the size */
  if (image < 0 || sys (140, image, 0, 0, (int) end, 2) < 0)
    {
      puts_ ("M refused ");
      puthex ("cannot open the image", 21);
      putch ('\n');
      flush ();
      return 0;
    }
  part_length = end[0] >> SECTOR_BITS;
  errnum = 0;
  if (!reiserfs_mount () || errnum)
    {
      char m[] = "reiserfs_mount failed, errnum 00";
      bytes = length (m);
      m[bytes - 2] = '0' + errnum / 10 % 10;
      m[bytes - 1] = '0' + errnum % 10;
      puts_ ("M refused ");
      puthex (m, bytes);
      putch ('\n');
      flush ();
      return 0;
    }
  puts_ ("M ok ");
  puthex (version, 4);
  puts_ (" - -\n");
  flush ();

  while ((cmd = getch ()) >= 0)
    {
      int n = 0, c, pid, status = 0;

      getch ();
      while ((c = getch ()) >= 0 && c != '\n')
	{
	  int low = getch ();
	  if (n < (int) sizeof (token) - 2)
	    token[n++] = nibble (c) * 16 + nibble (low);
	}
      token[n] = 0;
      pid = sys (2, 0, 0, 0, 0, 0);	/* fork */
      if (pid == 0)
	{
	  sys (27, 5, 0, 0, 0, 0);
	  if (cmd == 'l')
	    do_list (n);
	  else
	    do_read ();
	  flush ();
	  sys_exit (0);
	}
      sys (114, pid, (int) &status, 0, 0, 0);	/* wait4 */
      if (pid < 0 || status)
	{
	  char m[] = "crash_signal_00";
	  m[13] = '0' + (status & 127) / 10;
	  m[14] = '0' + (status & 127) % 10;
	  errnum = 0;
	  putch ('\n');
	  result (0, '?', -1, m);
	}
      puts_ ("E\n");
      flush ();
    }
  return 0;
}

__attribute__ ((used))
static void start (int *sp)
{
  sys_exit (run (sp[0], (char **) (sp + 1)));
}

__asm__ (".globl _start\n"
	 "_start:\n"
	 "  movl %esp, %eax\n"
	 "  andl $-16, %esp\n"
	 "  subl $12, %esp\n"
	 "  pushl %eax\n"
	 "  call start\n");
