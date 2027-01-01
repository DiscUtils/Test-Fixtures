# base UDF-VAL-EXTENT-002 at block size 2048 and revision 0x0150; /f is three blocks A, B, C written in one go. L and R
# depend on the base, so HOST edits it itself. R is the first free block above L+2
CASE = 'UDF-VAL-EXTENT-029'; ROUTE = 0
HOST = r'''
# the base is a Linux driver route: HOST runs it in the pinned kernel's VM and takes the image back
cat >g.sh <<EOF
mount -t devtmpfs dev /dev 2>/dev/null || :
mkdir -p /tmp/b; cd /tmp/b
truncate -s 4M img.img; $MKUDFFS --blocksize=2048 --media-type=hd --udfrev=0x0150 img.img
mount -t udf -o loop,noadinicb,longad img.img /mnt
{ head -c 2048 /dev/zero | tr '\\0' A; head -c 2048 /dev/zero | tr '\\0' B; head -c 2048 /dev/zero | tr '\\0' C; } >x
dd if=x of=/mnt/f bs=6144 count=1
sync; umount /mnt
cp img.img /job/
EOF
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --keep-job "$PWD/job" -- sh -eu "$PWD/g.sh"
cp job/img.img .; rm -rf job g.sh
cat >e.py <<'PY'
import sys
B = 2048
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
assert le(f, 2) == 261 and le(f + 168, 4) == 0
assert le(f + 172, 4) == 16 and le(f + 176, 4) == 6144, 'the base /f is not one extent'
L = le(f + 180, 4)
sbd = blk(le(pd + 68, 4))
def bit(n):
    return d[sbd + 24 + n // 8] >> (n % 8) & 1
R = next(n for n in range(L + 3, le(sbd + 16, 4)) if bit(n))
put(blk(R), bytes(d[blk(L):blk(L) + 2048]))
d[sbd + 24 + R // 8] &= ~(1 << R % 8) & 0xFF
d[sbd + 24 + L // 8] |= 1 << L % 8
retag(sbd)
put(f + 192, 4096, 4); put(f + 196, L + 1, 4); put(f + 200, bytes(d[f + 184:f + 186])); put(f + 202, bytes(d[f + 186:f + 192]))
put(f + 176, 2048, 4); put(f + 180, R, 4)
put(f + 172, 32, 4); put(f + 10, 192, 2)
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
CHECKS = [
    ('lvd', 212, 4, 2048),
    ('fe:/f', 0, 2, 261),
    ('fe:/f', 168, 4, 0),
    ('fe:/f', 172, 4, 32),
    ('fe:/f', 10, 2, 192),
    ('fe:/f', 56, 8, 6144),
    ('fe:/f', 64, 8, 3),
    ('fe:/f', 34, 2, ('mask', 7, 1)),
    ('nads:/f', 0, 4, 2),
    ('ad:/f:0', 0, 4, 2048),
    ('ad:/f:1', 0, 4, 4096),
    ('ad:/f:1', 8, 2, lambda i: num(i.get('ad:/f:0'), 8, 2)),
    ('ad:/f:1', 10, 6, lambda i: i.get('ad:/f:0')[10:16]),
    ('ad:/f:0', 4, 4, lambda i: num(i.get('ad:/f:0'), 4, 4) if num(i.get('ad:/f:0'), 4, 4) > num(i.get('ad:/f:1'), 4, 4) + 1 else 0),
    ('sbd', 0, 2, 264),
    ('sbd', 0, 2, lambda i: 264 if not i.get('sbd')[24 + num(i.get('ad:/f:0'), 4, 4) // 8] >> num(i.get('ad:/f:0'), 4, 4) % 8 & 1 else 0),
    ('sbd', 0, 2, lambda i: 264 if i.get('sbd')[24 + (num(i.get('ad:/f:1'), 4, 4) - 1) // 8] >> (num(i.get('ad:/f:1'), 4, 4) - 1) % 8 & 1 else 0),
    ('data:/f', 0, 6144, b'A' * 2048 + b'B' * 2048 + b'C' * 2048),
    *tags('fe:/f'),
]
