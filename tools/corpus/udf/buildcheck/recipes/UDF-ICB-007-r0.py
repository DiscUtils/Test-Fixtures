CASE = 'UDF-ICB-007'; ROUTE = 0
# base: UDF-ICB-001-r0; F and R come from the base, so copy and edits are in HOST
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

def R(i): return le(i.get('fsd')[404:408])
def ie(i): return blk(i, R(i) + 1)
def F(i): return le(ie(i)[40:44])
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
assert isfree(R + 1) and not any(d[pb(R + 1):pb(R + 2)]), 'R+1 is not free and blank'
F = max(after_used(), R + 2)
assert isfree(F) and not any(d[pb(F):pb(F + 1)])
copy(R, F); put(pb(F) + 12, F)
put(pb(F) + 36, 1000)      # labelled choice: the copy differs (uid), so that a wrong follow is visible
seal(pb(F))
ie = pb(R + 1)
for off, size, v in ((0, 2, 259), (2, 2, 3), (6, 2, 1), (10, 2, 36), (12, 4, R + 1), (20, 2, 4), (24, 2, 1), (27, 1, 3),
                     (36, 4, 2048), (40, 4, F), (44, 2, 0)):
    put(ie + off, v, size)
seal(ie)
save()
PYEOF
'''
CHECKS = [
    ('fe:/', 20, 2, 4),
    *sealed('fe:/'),
    ('fe:/', 36, 4, ('ne', 1000)),
    holds(lambda i: le(ie(i)[0:2]) == 259 and le(ie(i)[2:4]) == 3 and le(ie(i)[6:8]) == 1 and le(ie(i)[10:12]) == 36 and good(ie(i))),
    holds(lambda i: le(ie(i)[12:16]) == R(i) + 1 and le(ie(i)[20:22]) == 4 and le(ie(i)[24:26]) == 1 and ie(i)[27] == 3),
    holds(lambda i: le(ie(i)[36:40]) == 2048 and le(ie(i)[44:46]) == 0),
    holds(lambda i: le(blk(i, F(i))[0:2]) == 266 and le(blk(i, F(i))[12:16]) == F(i) and good(blk(i, F(i))) and le(blk(i, F(i))[36:40]) == 1000),
]
