/* <sys/ustat.h>, which glibc 2.28 removed: xfsprogs before 4.20 asks ustat(2) whether a device is mounted. */
#ifndef CORPUS_COMPAT_USTAT_H
#define CORPUS_COMPAT_USTAT_H
#include <sys/syscall.h>
#include <sys/types.h>
#include <unistd.h>
struct ustat { int f_tfree; unsigned long f_tinode; char f_fname[6]; char f_fpack[6]; };
static inline int ustat(dev_t dev, struct ustat *u) { return syscall(SYS_ustat, (unsigned)dev, u); }
#endif
