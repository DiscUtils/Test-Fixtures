# base UDF-EA-003 (FE, L_EA 24, mounted shortad, mkudffs default block size 512), then the edits of this record.
# B is the first run of 41 free blocks of the space bitmap; the bitmap is left as it was, as the record says
CASE = 'UDF-AD-047'; ROUTE = 0
HOST = r'''
# the base is a Linux driver route: HOST runs it in the pinned kernel's VM and takes the image back
cat >g.sh <<EOF
mount -t devtmpfs dev /dev 2>/dev/null || :
mkdir -p /tmp/b; cd /tmp/b
truncate -s 4M img.img; $MKUDFFS --udfrev=0x0150 img.img
mount -t udf -o loop,rw,shortad img.img /mnt
head -c 1536 /dev/zero | tr '\\0' A >/mnt/f
sync; umount /mnt
cp img.img /job/
EOF
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --keep-job "$PWD/job" -- sh -eu "$PWD/g.sh"
cp job/img.img .; rm -rf job g.sh
cat >e.py <<'PY'
import sys
B = 512
d = bytearray(open('img.img', 'rb').read())
def le(o, n):
    return int.from_bytes(d[o:o + n], 'little')
def put(o, v, n=None):
    if isinstance(v, int):
        v = v.to_bytes(n, 'little')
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
a = 256 * B
for n in range(le(a + 16, 4) // B):
    o = (le(a + 20, 4) + n) * B
    if le(o, 2) == 5:
        pd = o
    if le(o, 2) == 6:
        lvd = o
pstart = le(pd + 188, 4)
def blk(n):
    return (pstart + n) * B
def shape(f):
    base = 216 if le(f, 2) == 266 else 176
    return base, le(f + base - 8, 4), le(f + base - 4, 4)
def find(name):
    """(byte offset, logical block) of the file entry of a name in the root directory"""
    root = blk(le(blk(le(lvd + 252, 4)) + 404, 4))
    base, lea, lad = shape(root)
    area = bytes(d[root + base + lea:root + base + lea + lad])
    kind = le(root + 34, 2) & 7
    if kind != 3:
        step = 8 if kind == 0 else 16
        area = b''.join(bytes(d[blk(int.from_bytes(area[i + 4:i + 8], 'little')):][:int.from_bytes(area[i:i + 4], 'little') & 0x3FFFFFFF])
                        for i in range(0, len(area), step))
    o = 0
    while o + 38 <= len(area):
        lfi, liu = area[o + 19], int.from_bytes(area[o + 36:o + 38], 'little')
        nm = area[o + 38 + liu:o + 38 + liu + lfi]
        if nm[1:] == name.encode() and not area[o + 18] & 4:
            lbn = int.from_bytes(area[o + 24:o + 28], 'little')
            return blk(lbn), lbn
        o += (38 + lfi + liu + 3) & ~3
    sys.exit('no file ' + name)
f, fl = find('f')
assert le(f, 2) == 261 and le(f + 168, 4) == 0 and le(f + 172, 4) == 8
sad = bytes(d[f + 176:f + 184])
d[f + 176:f + 200] = bytes(24)
put(f + 200, sad)
e = f + 176
put(e, 262, 2); put(e + 2, le(f + 2, 2), 2); put(e + 6, le(f + 6, 2), 2); put(e + 10, 8, 2); put(e + 12, fl, 4)
put(e + 16, 24, 4); put(e + 20, 24, 4)
retag(e)
put(f + 168, 24, 4); put(f + 10, 192, 2)
retag(f)
sbd = blk(le(pd + 68, 4))
run = 0
for n in range(le(sbd + 16, 4)):
    run = run + 1 if d[sbd + 24 + n // 8] >> (n % 8) & 1 else 0
    if run == 41:
        break
assert run == 41
B0 = n - 40
for i in range(40):
    put(blk(B0 + i), bytes([i + 1]) * 512)
put(f + 172, 312, 4); put(f + 56, 20480, 8); put(f + 64, 40, 8); put(f + 10, 496, 2)
for i in range(38):
    put(f + 200 + 8 * i, 512, 4); put(f + 204 + 8 * i, B0 + i, 4)
put(f + 504, 0xC0000200, 4); put(f + 508, B0 + 40, 4)
o = blk(B0 + 40)
d[o:o + 512] = bytes(512)
put(o, 258, 2); put(o + 2, le(f + 2, 2), 2); put(o + 6, le(f + 6, 2), 2); put(o + 10, 24, 2); put(o + 12, B0 + 40, 4)
put(o + 16, 0, 4); put(o + 20, 16, 4)
put(o + 24, 512, 4); put(o + 28, B0 + 38, 4); put(o + 32, 512, 4); put(o + 36, B0 + 39, 4)
retag(o)
retag(f)
open('img.img', 'wb').write(d)
PY
python3 -I e.py; rm e.py
'''

def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def num(b, o, s):
    return int.from_bytes(b[o:o + s], 'little')
def tags(loc, at=0):
    # tag CRC and tag checksum of the descriptor at byte `at` of the located structure
    return [(loc, at + 8, 2, lambda i: crc(i.get(loc)[at + 16:at + 16 + num(i.get(loc), at + 10, 2)])),
            (loc, at + 4, 1, lambda i: (sum(i.get(loc)[at:at + 4]) + sum(i.get(loc)[at + 5:at + 16])) & 0xFF)]

def aed(i, path, n):
    a = i.ads(*i.lookup(path))[n]
    return i.pblock(a[3], a[4])
# a claim on an AED has no locator: compared against the anchor's tag identifier (2) when it holds, 0 when not
def holds(c):
    return 2 if c else 0
def aedtag(b):
    return (num(b, 8, 2) == crc(b[16:16 + num(b, 10, 2)])
            and b[4] == (sum(b[:4]) + sum(b[5:16])) & 0xFF)
CHECKS = [
    ('fe:/f', 0, 2, 261),
    ('fe:/f', 168, 4, 24),
    ('fe:/f', 172, 4, 312),
    ('fe:/f', 56, 8, 20480),
    ('fe:/f', 64, 8, 40),
    ('fe:/f', 10, 2, 496),
    ('fe:/f', 34, 2, ('mask', 7, 0)),
    ('fe:/f', 176, 2, 262),
    ('nads:/f', 0, 4, 41),
    ('ad:/f:0', 0, 4, 512),
    ('ad:/f:37', 4, 4, lambda i: i.ads(*i.lookup('/f'))[0][4] + 37),
    ('ad:/f:38', 0, 4, 0xC0000200),
    ('ad:/f:38', 4, 4, lambda i: i.ads(*i.lookup('/f'))[0][4] + 40),
    ('ad:/f:39', 4, 4, lambda i: i.ads(*i.lookup('/f'))[0][4] + 38),
    ('ad:/f:40', 4, 4, lambda i: i.ads(*i.lookup('/f'))[0][4] + 39),
    ('avdp', 0, 2, lambda i: holds(num(aed(i, '/f', 38), 0, 2) == 258)),
    ('avdp', 0, 2, lambda i: holds(num(aed(i, '/f', 38), 2, 2) == num(i.get('fe:/f'), 2, 2))),
    ('avdp', 0, 2, lambda i: holds(num(aed(i, '/f', 38), 6, 2) == num(i.get('fe:/f'), 6, 2))),
    ('avdp', 0, 2, lambda i: holds(num(aed(i, '/f', 38), 10, 2) == 24)),
    ('avdp', 0, 2, lambda i: holds(num(aed(i, '/f', 38), 12, 4) == i.ads(*i.lookup('/f'))[38][4])),
    ('avdp', 0, 2, lambda i: holds(num(aed(i, '/f', 38), 16, 4) == 0 and num(aed(i, '/f', 38), 20, 4) == 16)),
    ('avdp', 0, 2, lambda i: holds(aedtag(aed(i, '/f', 38)))),
    ('data:/f', 0, 20480, b''.join(bytes([n + 1]) * 512 for n in range(40))),
    *tags('fe:/f'),
]
