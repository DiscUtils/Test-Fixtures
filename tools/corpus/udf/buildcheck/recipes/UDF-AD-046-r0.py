# base UDF-AD-010. The record allows a consistent link, a broken one or the base 0: the consistent link is
# written (previousAllocExtLocation of AED 1 = block of AED 0), a value the base decides, so HOST edits it itself
CASE = 'UDF-AD-046'; ROUTE = 0
HOST = r'''
# the base is a Linux driver route: HOST runs it in the pinned kernel's VM and takes the image back
cat >g.sh <<EOF
mount -t devtmpfs dev /dev 2>/dev/null || :
mkdir -p /tmp/b; cd /tmp/b
truncate -s 4M img.img; $MKUDFFS --blocksize=512 --media-type=hd img.img
mount -t udf -o loop,noadinicb,shortad img.img /mnt
head -c 512 /dev/zero | tr '\\0' A >chunk
i=0; while [ \$i -lt 98 ]; do cat chunk >>/mnt/a; cat chunk >>/mnt/b; i=\$((i+1)); done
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
f, fl = find('a')
base, lea, lad = shape(f)
first = le(f + base + lea + 36 * 8 + 4, 4)        # the type 3 short_ad in the last slot of the file entry
second = le(blk(first) + 24 + 60 * 8 + 4, 4)      # and the one in the last slot of the first AED
o = blk(second)
assert le(o, 2) == 258 and le(o + 16, 4) == 0
put(o + 16, le(blk(le(lvd + 252, 4)) + 404, 4), 4)     # broken form: the root directory's entry
retag(o)
open('b.img', 'wb').write(d)
put(o + 16, first, 4)
retag(o)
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
    ('ad:/a:36', 0, 4, 0xC0000000 | 512),
    ('ad:/a:97', 0, 4, 0xC0000000 | 512),
    ('nads:/a', 0, 4, 100),
    ('avdp', 0, 2, lambda i: holds(num(aed(i, '/a', 97), 0, 2) == 258)),
    ('avdp', 0, 2, lambda i: holds(num(aed(i, '/a', 97), 16, 4) == i.ads(*i.lookup('/a'))[36][4])),
    ('avdp', 0, 2, lambda i: holds(num(aed(i, '/a', 36), 16, 4) == 0)),
    ('avdp', 0, 2, lambda i: holds(aedtag(aed(i, '/a', 97)))),
    ('data:/a', 0, 98 * 512, b'A' * (98 * 512)),
]
CHECKS += [
    ('b!avdp', 0, 2, lambda i: holds(num(aed(i, '/a', 97), 16, 4) == num(i.get('fsd'), 404, 4))),
    ('b!avdp', 0, 2, lambda i: holds(num(i.get('fsd'), 404, 4) not in [a[4] for a in i.ads(*i.lookup('/a'))])),
    ('b!avdp', 0, 2, lambda i: holds(num(aed(i, '/a', 36), 16, 4) == 0)),
    ('b!avdp', 0, 2, lambda i: holds(aedtag(aed(i, '/a', 97)))),
]
