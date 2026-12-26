# F is the first free block after the root entry; the TD takes the FSD's tag serial number (not given, a choice)
CASE = 'UDF-FSD-017'; ROUTE = 0
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --udfrev=0x0150 --ad=inicb img.img
cat >e.py <<'PY'
import sys
def load(name):
    global d, B, pstart, lvd, pd, maps, vat
    d = bytearray(open(name, 'rb').read())
    B = next(b for b in (512, 1024, 2048, 4096) if d[256 * b:256 * b + 2] == b'\x02\x00' and le(256 * b + 12, 4) == 256)
    a = 256 * B
    for n in range(le(a + 16, 4) // B):
        o = (le(a + 20, 4) + n) * B
        if le(o, 2) == 5:
            pd = o
        if le(o, 2) == 6:
            lvd = o
    pstart = le(pd + 188, 4)
    maps, o = [], lvd + 440
    for _ in range(le(lvd + 268, 4)):
        maps.append(bytes(d[o:o + d[o + 1]]))
        o += d[o + 1]
    vat = None
def save(name):
    open(name, 'wb').write(d)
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
def cksum(o):
    d[o + 4] = (sum(d[o:o + 4]) + sum(d[o + 5:o + 16])) & 0xFF
def retag(o):
    put(o + 8, crc(d[o + 16:o + 16 + le(o + 10, 2)]), 2)
    cksum(o)
def vatfe():
    for n in range(len(d) // B - 1, 256, -1):
        o = n * B
        if le(o, 2) in (261, 266) and d[o + 27] == 248:
            return o
    sys.exit('no VAT file entry')
def blk(lbn, ref=0):
    """byte offset of a logical block"""
    global vat
    m = maps[ref]
    if m[0] == 2 and b'*UDF Virtual Partition' in m:
        if vat is None:
            f = vatfe()
            base = 216 if le(f, 2) == 266 else 176
            lea, lad = le(f + base - 8, 4), le(f + base - 4, 4)
            assert le(f + 34, 2) & 7 == 3, 'VAT data is not in the ICB'
            data = bytes(d[f + base + lea:f + base + lea + lad])
            vat = data[int.from_bytes(data[:2], 'little'):]
        lbn = int.from_bytes(vat[4 * lbn:4 * lbn + 4], 'little')
    return (pstart + lbn) * B
def fsdoff():
    return blk(le(lvd + 252, 4), le(lvd + 256, 2))
def shape(f):
    base = 216 if le(f, 2) == 266 else 176
    return base, le(f + base - 8, 4), le(f + base - 4, 4)
def extents(f, ref):
    """[(byte offset, length)] of a directory's data"""
    base, lea, lad = shape(f)
    if le(f + 34, 2) & 7 == 3:
        return [(f + base + lea, lad)]
    step = 8 if le(f + 34, 2) & 7 == 0 else 16
    out = []
    for o in range(f + base + lea, f + base + lea + lad, step):
        n = le(o, 4) & 0x3FFFFFFF
        if n:
            out.append((blk(le(o + 4, 4), ref if step == 8 else le(o + 8, 2)), n))
    return out
def root():
    f = fsdoff()
    return blk(le(f + 404, 4), le(f + 408, 2)), le(f + 408, 2)
def fids(f, ref):
    """[(byte offset of the FID, name)]; a FID does not cross an extent in these images"""
    out = []
    for start, n in extents(f, ref):
        o = start
        while o + 38 <= start + n:
            assert le(o, 2) == 257, 'no FID at %d' % o
            lfi, liu = d[o + 19], le(o + 36, 2)
            nm = bytes(d[o + 38 + liu:o + 38 + liu + lfi])
            out.append((o, '' if not nm else nm[1:].decode('latin-1' if nm[0] == 8 else 'utf-16-be')))
            o += (38 + lfi + liu + 3) & ~3
    return out
def lookup(path):
    f, ref = root()
    for part in [p for p in path.split('/') if p]:
        o = next((o for o, n in fids(f, ref) if n == part), None)
        if o is None:
            sys.exit('no ' + part)
        ref = le(o + 28, 2)
        f = blk(le(o + 24, 4), ref)
    return f, ref
def fid(path):
    """(byte offset of the FID, byte offset of the directory's entry)"""
    head, _, name = path.rpartition('/')
    f, ref = lookup(head)
    return next(o for o, n in fids(f, ref) if n == name), f
def retag_fid(o, f):
    retag(o)
    if le(f + 34, 2) & 7 == 3:     # the FID lies in the file entry, whose CRC covers it
        retag(f)
load('img.img')
s = fsdoff()
fsdlbn = le(lvd + 252, 4)
R = le(s + 404, 4)
assert R == fsdlbn + 1, 'the root entry is not in the block after the FSD: %d, FSD %d' % (R, fsdlbn)
assert le(pd + 64, 4) & 0x3FFFFFFF, 'no unallocated space bitmap'
bm = blk(le(pd + 68, 4))
assert le(bm, 2) == 264
def free(n):
    return d[bm + 24 + n // 8] >> (n % 8) & 1
F = next(n for n in range(R + 1, le(bm + 16, 4)) if free(n))
new, old = blk(F), blk(R)
put(new, bytes(d[old:old + B])); put(new + 12, F, 4)
put(s + 404, F, 4)
base, lea, lad = shape(new)
o = new + base + lea
assert le(new + 34, 2) & 7 == 3 and le(o, 2) == 257 and d[o + 19] == 0 and le(o + 24, 4) == R
put(o + 24, F, 4); put(o + 12, F, 4)
retag_fid(o, new)
put(old, bytes(B))
put(old, 8, 2); put(old + 2, 2, 2); put(old + 6, le(s + 6, 2), 2); put(old + 12, R, 4)
cksum(old)
d[bm + 24 + F // 8] &= ~(1 << (F % 8)) & 0xFF
a = 256 * B
for ext in (16, 24):
    for n in range(le(a + ext, 4) // B):
        v = (le(a + ext + 4, 4) + n) * B
        if le(v, 2) == 6:
            put(v + 248, 2 * B, 4); retag(v)
last = None
for n in range(le(lvd + 432, 4) // B):
    v = (le(lvd + 436, 4) + n) * B
    if le(v, 2) != 9:
        break
    last = v
put(last + 80, le(last + 80, 4) - 1, 4)
retag(last)
retag(s)
save('img.img')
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
def num(b, o, s=4):
    return int.from_bytes(b[o:o + s], 'little')
def tags(loc, at=0):
    # tag CRC and tag checksum of the descriptor at byte `at` of the located structure
    k = loc.split('!')[-1]
    return [(loc, at + 8, 2, lambda i: crc(i.get(k)[at + 16:at + 16 + num(i.get(k), at + 10, 2)])),
            (loc, at + 4, 1, lambda i: (sum(i.get(k)[at:at + 4]) + sum(i.get(k)[at + 5:at + 16])) & 0xFF)]
def ok(cond):
    # a claim no locator reaches: expected 2 (the anchor's tag identifier) when true, 0 when false
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0)
def after(i):
    # the block after the FSD
    return i.pblock(0, num(i.get('lvd'), 252) + 1)
def bit(i, n):
    # bit n of the unallocated space bitmap (1 = free)
    at = num(i.get('pd'), 68) * i.bs + 24 + n // 8
    return i.pblock(0, at // i.bs)[at % i.bs] >> (n % 8) & 1
CHECKS = [
    ('lvd', 248, 4, 1024), ('rvds:6', 248, 4, 1024),
    ok(lambda i: num(i.get('fsd'), 404) > num(i.get('lvd'), 252) + 1),       # the root entry moved away
    ('fe:/', 0, 2, 261), ('fe:/', 34, 2, ('mask', 7, 3)), ('fe:/', 168, 4, 0), ('fe:/', 12, 4, lambda i: i.get('fsd')[404:408]),
    ('fe:/', 188, 4, lambda i: i.get('fsd')[404:408]),        # parent FID tagLocation (176 + 12)
    ('fe:/', 200, 4, lambda i: i.get('fsd')[404:408]),        # parent FID icb block (176 + 24)
    ok(lambda i: after(i)[0:4] == b'\x08\x00\x02\x00' and num(after(i), 10, 2) == 0 and num(after(i), 8, 2) == 0),
    ok(lambda i: num(after(i), 12) == num(i.get('lvd'), 252) + 1),
    ok(lambda i: after(i)[4] == (sum(after(i)[:4]) + sum(after(i)[5:16])) & 0xFF),
    ok(lambda i: not bit(i, num(i.get('fsd'), 404)) and not bit(i, num(i.get('lvd'), 252) + 1)),     # both blocks allocated
    ('lvid', 80, 4, lambda i: sum(bit(i, n) for n in range(num(i.get('sbd'), 16)))),
    *tags('fsd'), *tags('lvd'), *tags('rvds:6'), *tags('fe:/'), *tags('fe:/', 176), *tags('lvid'),
]
CHECKS += [ok(lambda i: num(after(i), 6, 2) == num(i.get('fsd'), 6, 2)), ok(lambda i: num(after(i), 2, 2) == 2)]
