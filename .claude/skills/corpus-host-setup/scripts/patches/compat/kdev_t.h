/* lvm2 2.02.05: libdm includes "kdev_t.h", which its tree does not hold. The macros it takes from it, from glibc. */
#ifndef CORPUS_KDEV_T_H
#define CORPUS_KDEV_T_H
#include <sys/sysmacros.h>
#define MAJOR(x) major(x)
#define MINOR(x) minor(x)
#define MKDEV(ma, mi) makedev((ma), (mi))
#endif
