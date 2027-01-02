/* Stub of GRUB legacy 0.97's shared.h: only what fsys_reiserfs.c uses. Implemented in harness.c. */
#define SECTOR_SIZE 0x200
#define SECTOR_BITS 9

#define FSYS_BUFLEN 0x8000		/* GRUB's real size */
extern char h_fsys_buf[];
#define FSYS_BUF h_fsys_buf

/* GRUB's values */
#define ERR_BAD_FILETYPE 3
#define ERR_FILELENGTH 10
#define ERR_FILE_NOT_FOUND 15
#define ERR_FSYS_CORRUPT 16
#define ERR_SYMLINK_LOOP 24
#define ERR_OUTSIDE 18			/* out of the disk */

typedef __SIZE_TYPE__ size_t;
#define NULL ((void *) 0)

extern int errnum, filepos, filemax, part_length, print_possibilities;
extern void (*disk_read_hook) (int, int, int);
extern void (*disk_read_func) (int, int, int);

int devread (int sector, int byte_offset, int byte_len, char *buf);
int substring (const char *s1, const char *s2);
int isspace (int c);
void print_a_completion (char *name);
void *grub_memmove (void *to, const void *from, int len);
void *h_memcpy (void *to, const void *from, size_t len);
void *memset (void *start, int c, size_t len);
int printf (const char *format, ...);
#define memcpy h_memcpy
