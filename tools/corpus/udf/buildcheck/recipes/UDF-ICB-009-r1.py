CASE = 'UDF-ICB-009'; ROUTE = 1
# base: UDF-ICB-001-r0; R is read from the base, so the edits are in HOST
def le(b): return int.from_bytes(b, 'little')
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def csum(b): return (sum(b[:4]) + sum(b[5:16])) & 0xFF
def sealed(loc):     # CRC and tag checksum recomputed
    return [(loc, 8, 2, lambda i: crc(i.get(loc)[16:16 + le(i.get(loc)[10:12])])), (loc, 4, 1, lambda i: csum(i.get(loc)))]
def blk(i, n): return i.block(i.pstart(0) + n)            # block n of partition 0
def good(b): return b[4] == csum(b) and le(b[8:10]) == crc(b[16:16 + le(b[10:12])])
def holds(f): return ('avdp', 0, 2, lambda i: 2 if f(i) else 0)     # a claim over blocks no locator reaches (2: it holds)
HOST = r'''
truncate -s 8M img.img; $MKUDFFS --blocksize=2048 img.img
python3 -I - <<'PYEOF'
import struct
d = bytearray(open('img.img', 'rb').read())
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
def vds(ident, at=16):
    a = 256 * bs
    n, loc = le(a + at) // bs, le(a + at + 4)
    return next(b * bs for b in range(loc, loc + n) if le(b * bs, 2) == ident)
pd, lvd = vds(5), vds(6)
P, L = le(pd + 188), le(pd + 192)
def pb(n): return (P + n) * bs
def fsd(): return pb(le(lvd + 252))
def rootlbn(): return le(fsd() + 404)
def entry(n):
    o = pb(n)
    assert le(o, 2) in (261, 266), 'no file entry at %d' % n
    return o
def data_at(o): h = 216 if le(o, 2) == 266 else 176; return o + h + le(o + h - 8)
def sbd(): return pb(le(pd + 68))
def isfree(n): return d[sbd() + 24 + n // 8] >> (n % 8) & 1
def after_used(): return max(n for n in range(L) if not isfree(n)) + 1
def lvid():
    n, loc = le(lvd + 432) // bs, le(lvd + 436)
    hit = None
    for b in range(loc, loc + n):
        if le(b * bs, 2) != 9: break
        hit = b
    return hit
def copy(src, dst): d[pb(dst):pb(dst) + bs] = d[pb(src):pb(src) + bs]
def save(): open('img.img', 'r+b').write(d)
R = rootlbn(); root = entry(R)
put(root + 28, R); put(root + 32, 0, 2)      # the record edits
seal(root)
save()
PYEOF
'''
CHECKS = [
    ('fe:/', 28, 4, lambda i: le(i.get('fsd')[404:408])),
    ('fe:/', 32, 2, 0),
    ('fe:/', 20, 2, 4),
    *sealed('fe:/'),
]
