CASE = 'UDF-FID-271'; ROUTE = 0
# base UDF-FID-002 (the GUEST of its recipe), run from HOST
def le(b, o=0, n=4):
    return int.from_bytes(b[o:o + n], 'little')
def crc16(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def good(b):
    """tag checksum and descriptor CRC of the descriptor at b[0] are right"""
    n = le(b, 10, 2)
    return (sum(b[:4]) + sum(b[5:16])) & 0xFF == b[4] and 16 + n <= len(b) and crc16(b[16:16 + n]) == le(b, 8, 2)
# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def ok(cond, img=''):
    return (img + 'avdp', 0, 2, lambda i: 2 if cond(i) else 0)
def sealed(loc, at=0, img=''):
    return ok(lambda i: good(i.get(loc)[at:]), img)
HOST = r'''
# the base is a Linux driver route: HOST runs it in the pinned kernel's VM and takes the image back
cat >g.sh <<EOF
mount -t devtmpfs dev /dev 2>/dev/null || :
mkdir -p /tmp/b; cd /tmp/b
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop img.img /mnt
mkdir /mnt/dir1
sync; umount /mnt
cp img.img /job/
EOF
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --keep-job "$PWD/job" -- sh -eu "$PWD/g.sh"
cp job/img.img .; rm -rf job g.sh
python3 -I - <<'PYEOF'
import struct
NAME = 'img.img'
d = bytearray(open(NAME, 'rb').read())
def le(o, n=4): return int.from_bytes(d[o:o + n], 'little')
def put(o, v, n=4):
    v = v.to_bytes(n, 'little') if isinstance(v, int) else v
    d[o:o + len(v)] = v
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def retag(o):
    put(o + 8, crc(d[o + 16:o + 16 + le(o + 10, 2)]), 2)
    d[o + 4] = (sum(d[o:o + 4]) + sum(d[o + 5:o + 16])) & 0xFF
BS = next(b for b in (512, 1024, 2048, 4096) if le(256 * b, 2) == 2 and le(256 * b + 12) == 256)
def vds(t, at=16):
    a = 256 * BS
    n, loc = le(a + at) // BS, le(a + at + 4)
    return next(b * BS for b in range(loc, loc + n) if le(b * BS, 2) == t)
def P(n): return (le(vds(5) + 188) + n) * BS
def LVID(): return le(vds(6) + 436) * BS
def rootfe(): return P(le(P(le(vds(6) + 252)) + 404))
def save(name=NAME): open(name, 'wb').write(d)
r = rootfe()
h = 216 if le(r, 2) == 266 else 176
assert le(r + 34, 2) & 7 == 3, 'root directory is not in its file entry'
o = r + h + le(r + h - 8)
assert le(o, 2) == 257 and d[o + 19] == 0 and le(o + 36, 2) == 0 and d[o + 18] == 0x0A, 'first FID is not the parent entry'
d[o + 19] = 2
put(o + 38, bytes.fromhex('0841'))
retag(o)
retag(r)
save()
PYEOF
'''
def rootlbn(i):
    return le(i.fsd(), 404)
CHECKS = [
    ('fid:/A', 18, 1, 0x0A), ('fid:/A', 19, 1, 2), ('fid:/A', 36, 2, 0), ('fid:/A', 38, 2, b'\x08A'),
    ('fid:/A', 24, 4, rootlbn), ('fid:/A', 28, 2, 0), ('fid:/A', 10, 2, 24), ('fidpos:/A', 0, 8, 0),
    ok(lambda i: len(i.get('fid:/A')) == 40), ('fidpos:/dir1', 0, 8, 40), ('nfids:/', 0, 4, 2),
    ('fe:/', 56, 8, lambda i: 40 + len(i.get('fid:/dir1'))),
    sealed('fid:/A'), sealed('fe:/'),
]
