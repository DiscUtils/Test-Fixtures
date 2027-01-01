CASE = 'UDF-VAL-VAT-009'; ROUTE = 1
# 2048 blocks of 2048 = 4 MiB, not pre-created (mkudffs makes the file). Block numbers depend on the base: record edits are raw bytes in HOST.

def le(b): return int.from_bytes(b, 'little')
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def csum(b): return (sum(b[:4]) + sum(b[5:16])) & 0xFF
def good(b): return b[4] == csum(b) and le(b[8:10]) == crc(b[16:16 + le(b[10:12])])
def tags(loc):     # tag CRC and tag checksum of the located descriptor
    return [(loc, 8, 2, lambda i: crc(i.get(loc)[16:16 + le(i.get(loc)[10:12])])), (loc, 4, 1, lambda i: csum(i.get(loc)))]
def holds(f): return ('avdp', 0, 2, lambda i: 2 if f(i) else 0)     # a claim no locator reaches (2: it holds)

def vloc(i):      # (physical, partition) block of the VAT file entry
    n = le(i.vatfe()[12:16]); return (i.pstart(0) + n, n)
HOST = r'''
cat >vat.py <<'PYEOF'
import struct, sys
K = int(sys.argv[2])
d = bytearray(open(sys.argv[1], 'rb').read())
def le(o, n=4): return int.from_bytes(d[o:o + n], 'little')
def put(o, v, n=4): d[o:o + n] = v.to_bytes(n, 'little')
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def csum(o): d[o + 4] = (sum(d[o:o + 4]) + sum(d[o + 5:o + 16])) & 0xFF
def seal(o): put(o + 8, crc(d[o + 16:o + 16 + le(o + 10, 2)]), 2); csum(o)
bs = next(b for b in (512, 1024, 2048, 4096) if le(256 * b, 2) == 2 and le(256 * b + 12) == 256)
def vds(ident):
    a = 256 * bs
    n, loc = le(a + 16) // bs, le(a + 20)
    return next(b * bs for b in range(loc, loc + n) if le(b * bs, 2) == ident)
pd, lvd = vds(5), vds(6)
P = le(pd + 188)
def pb(n): return (P + n) * bs
def lvid():
    n, loc = le(lvd + 432) // bs, le(lvd + 436)
    hit = None
    for b in range(loc, loc + n):
        if le(b * bs, 2) != 9: break
        hit = b * bs
    return hit
def save(): open(sys.argv[1], 'r+b').write(d)
def vat_block():      # the VAT file entry: the last file entry of the image
    for n in range(len(d) // bs - 1, 256, -1):
        if le(n * bs, 2) in (261, 266) and d[n * bs + 27] in (0, 248):
            return n
    raise SystemExit('no VAT file entry')
vn = vat_block(); vf = vn * bs
V = vn - P                       # partition block of the VAT file entry
efe = le(vf, 2) == 266
hdr = 216 if efe else 176
ea = le(vf + hdr - 8)
ds = vf + hdr + ea               # in-ICB data
n0 = le(vf + 56, 8)
old = bytes(d[ds:ds + n0])
def blank(a, b): assert not any(d[pb(a):pb(b)]), 'the blocks before the VAT file entry are not blank'
def icb_flags(form): put(vf + 34, le(vf + 34, 2) & ~7 | form, 2)

assert efe and ea == 0 and n0 == 160 and le(vf + 34, 2) & 7 == 3
blank(V - 1, V)
d[pb(V - 1):pb(V - 1) + 160] = old
icb_flags(1)
put(vf + 56, 160, 8); put(vf + 64, 160, 8); put(vf + 72, 1, 8); put(vf + 212, 16)
d[vf + 216:vf + 376] = struct.pack('<IIH6x', 160, V - 1, 0) + bytes(144)
put(vf + 10, 216, 2); seal(vf)
save()
PYEOF
$MKUDFFS --media-type=cdr --udfrev=0x0201 --blocksize=2048 --minblocks=2048 img.img 2048
python3 -I vat.py img.img 0
'''
CHECKS = [
    ('vatfe', 0, 2, 266),
    ('vatfe', 27, 1, 248),
    ('vatfe', 34, 2, ('mask', 7, 1)),
    ('vatfe', 56, 8, 160),
    ('vatfe', 64, 8, 160),
    ('vatfe', 72, 8, 1),
    ('vatfe', 212, 4, 16),
    ('vatfe', 10, 2, 216),
    *tags('vatfe'),
    ('vatfe', 216, 4, 160),
    ('vatfe', 220, 4, lambda i: vloc(i)[1] - 1),
    ('vatfe', 224, 2, 0),
    ('vatfe', 232, 144, bytes(144)),
    ('vat', 0, 2, 152),
    ('fe:/', 0, 2, 266),
    holds(lambda i: i.block(i.nblocks - 1)[:216] == i.vatfe()[:216]),
]
