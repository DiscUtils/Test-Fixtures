# base UDF-EA-003, built here from its record; its EAHD tag holds the block of the file entry, which the base
# decides, so HOST makes both sets of edits itself
CASE = 'UDF-EA-058'; ROUTE = 0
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
sad = bytes(d[f + 200:f + 208])
put(f + 296, sad)
d[f + 200:f + 296] = bytes(96)
for off, val in [(0, b'\x00\x08\x00\x00'), (4, b'\x01'), (5, b'\x00\x00\x00'), (8, b'`\x00\x00\x00'), (12, b'0\x00\x00\x00'), (16, b'\x00*UDF OS/400 DirInfo\x00\x00\x00\x00P\x01\x07\x00\x00\x00\x00\x00'), (48, b'J\x06\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00')]:
    put(f + 200 + off, val)
put(f + 168, 120, 4); put(f + 192, 24, 4); put(f + 196, 120, 4)
retag(f + 176)
put(f + 10, 288, 2)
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
    ('fe:/f', 0, 2, 261),
    ('fe:/f', 27, 1, 5),
    ('fe:/f', 168, 4, 120),
    ('fe:/f', 10, 2, 288),
    ('fe:/f', 172, 4, 8),
    ('fe:/f', 34, 2, ('mask', 7, 0)),
    ('fe:/f', 56, 8, 1536),
    ('fe:/f', 176, 2, 262),
    ('fe:/f', 186, 2, 8),
    ('fe:/f', 188, 4, lambda i: num(i.get('fid:/f'), 24, 4)),
    ('fe:/f', 192, 4, 24),
    ('fe:/f', 196, 4, 120),
    ('fe:/f', 296, 4, 1536),
    ('data:/f', 0, 1536, b'A' * 1536),
    ('fe:/f', 200, 4, b'\x00\x08\x00\x00'),
    ('fe:/f', 204, 1, b'\x01'),
    ('fe:/f', 205, 3, b'\x00\x00\x00'),
    ('fe:/f', 208, 4, b'`\x00\x00\x00'),
    ('fe:/f', 212, 4, b'0\x00\x00\x00'),
    ('fe:/f', 216, 32, b'\x00*UDF OS/400 DirInfo\x00\x00\x00\x00P\x01\x07\x00\x00\x00\x00\x00'),
    ('fe:/f', 248, 48, b'J\x06\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00'),
    ('fe:/f', 248, 2, 1610),
    ('fe:/f', 248, 2, lambda i: sum(i.get('fe:/f')[200:248]) & 0xFFFF),
    *tags('fe:/f'),
    *tags('fe:/f', 176),
]
