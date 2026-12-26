CASE = 'UDF-MISC-195'; ROUTE = 0
WRITER = ('udftools@1.0.0b1',)
# the LD_PRELOAD interposer of the route, written from the record; disc and track info layouts from cdrwtool.h@1.0.0b1
# DOUBT route not tried by anyone: cdrwtool under an ioctl interposer
HOST = r'''
cat >shim.c <<'EOF'
#include <errno.h>
#include <fcntl.h>
#include <stdarg.h>
#include <string.h>
#include <unistd.h>
#include <sys/syscall.h>
#include <linux/cdrom.h>
#define U 8192
static void be(unsigned char *p, unsigned v) { p[0] = v >> 24; p[1] = v >> 16; p[2] = v >> 8; p[3] = v; }
int ioctl(int fd, unsigned long req, ...)
{
    va_list ap; va_start(ap, req); void *arg = va_arg(ap, void *); va_end(ap);
    if (req == CDROM_DRIVE_STATUS) return CDS_DISC_OK;
    if (req == CDROM_DISC_STATUS) return CDS_DATA_1;
    if (req == CDROM_CLEAR_OPTIONS || req == CDROM_SET_OPTIONS || req == CDROM_LOCKDOOR) return 0;
    if (req != CDROM_SEND_PACKET) return syscall(SYS_ioctl, fd, req, arg);
    struct cdrom_generic_command *c = arg;
    unsigned char *b = c->buffer;
    if (c->cmd[0] == 0x2a) {
        unsigned lba = (unsigned)c->cmd[2] << 24 | c->cmd[3] << 16 | c->cmd[4] << 8 | c->cmd[5], n = c->cmd[8];
        if (lba + n > U) { errno = EIO; return -1; }
        int o = open("img.img", O_WRONLY);
        int ok = o >= 0 && pwrite(o, b, n * 2048, (off_t)lba * 2048) == (ssize_t)(n * 2048);
        if (o >= 0) close(o);
        if (!ok) { errno = EIO; return -1; }
        return 0;
    }
    if (c->data_direction == CGC_DATA_READ && b) {
        unsigned len = c->buflen;
        unsigned char r[512];
        memset(r, 0, sizeof r);
        if (c->cmd[0] == 0x5c) { be(r + 4, 2 << 20); be(r + 8, 2 << 20); }
        if (c->cmd[0] == 0x5a) r[1] = 0x40;
        if (c->cmd[0] == 0x51) { r[1] = 32; r[21] = 2; r[22] = 15; r[23] = 27; }   /* lead-out 02:15:27 */
        if (c->cmd[0] == 0x52) { r[1] = 26; r[6] = 0x30; }                          /* fp and packet */
        memcpy(b, r, len < sizeof r ? len : sizeof r);
    }
    return 0;
}
EOF
gcc -shared -fPIC -O1 -o shim.so shim.c
truncate -s $((8192*2048)) img.img
printf '\n' | LD_PRELOAD=$PWD/shim.so $CDRWTOOL -d img.img -q
rm shim.c shim.so
'''
def plen(i):
    p = i.vds(5)
    start, n = int.from_bytes(p[188:192], 'little'), int.from_bytes(p[192:196], 'little')
    return n if start + n > i.nblocks else 0       # partition longer than the medium's U blocks
def past(loc, off):
    def f(i):
        v = int.from_bytes(i.get(loc)[off:off + 4], 'little')
        return v if v >= i.nblocks else 0
    return f
CHECKS = [
    ('pd', 192, 4, plen),
    ('pmap:0', 5, 23, b'*UDF Sparable Partition'),
    ('pmap:0', 42, 1, 2),
    ('pmap:0', 52, 4, past('pmap:0', 52)),         # second sparing table lies past the end: never written
    ('avdp', 28, 4, past('avdp', 28)),             # reserve sequence lies past the end
]
