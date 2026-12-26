# 2048 blocks is a choice of image size; the root and the VAT file entry are edited where the VAT maps them
CASE = 'UDF-FID-052'; ROUTE = 0
HOST = r'''
$MKUDFFS --media-type=cdr --udfrev=0x0201 --new-file img.img 2048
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
f, ref = root()
v = vatfe()
assert ref == 1 and le(f, 2) == 266 and le(f + 208, 4) == 0 and le(f + 212, 4) == 40
p = f + 216
n = p + 40
put(n, bytes(64))
put(n, 257, 2); put(n + 2, 3, 2); put(n + 6, bytes(d[p + 6:p + 8])); put(n + 10, 48, 2); put(n + 12, bytes(d[p + 12:p + 16]))
put(n + 16, 1, 2); put(n + 18, 1, 1); put(n + 19, 23, 1)
put(n + 20, 2048, 4); put(n + 24, v // B - pstart, 4); put(n + 28, 0, 2)
put(n + 38, b'\x08*UDF Virtual Alloc Tbl')
retag(n)
for off, size in ((56, 8), (64, 8), (212, 4), (10, 2)):
    put(f + off, le(f + off, size) + 64, size)
retag(f)
put(v + 48, 1, 2)
retag(v)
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
CHECKS = [
    ('lvd', 268, 4, 2), ('pmap:1', 5, 22, b'*UDF Virtual Partition'), ('fsd', 408, 2, 1),
    ('fe:/', 0, 2, 266), ('fe:/', 34, 2, ('mask', 7, 3)), ('fe:/', 56, 8, 104), ('fe:/', 64, 8, 104), ('fe:/', 212, 4, 104),
    ('fe:/', 10, 2, 304),
    ('data:/', 40, 2, 257), ('data:/', 42, 2, 3), ('data:/', 46, 2, lambda i: i.get('data:/')[6:8]),
    ('data:/', 50, 2, 48), ('data:/', 52, 4, lambda i: i.get('data:/')[12:16]),
    ('data:/', 56, 2, 1), ('data:/', 58, 1, 1), ('data:/', 59, 1, 23), ('data:/', 60, 4, 2048),
    ('data:/', 64, 4, lambda i: i.get('vatfe')[12:16]), ('data:/', 68, 2, 0), ('data:/', 70, 6, bytes(6)),
    ('data:/', 76, 2, 0), ('data:/', 78, 23, b'\x08*UDF Virtual Alloc Tbl'), ('data:/', 101, 3, bytes(3)),
    ('vatfe', 27, 1, 248), ('vatfe', 48, 2, 1),
    *tags('data:/', 40), *tags('fe:/'), *tags('vatfe'),
]
