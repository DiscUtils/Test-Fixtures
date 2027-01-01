CASE = 'UDF-VAL-METAPART-001'; ROUTE = 0

def le(b, o=0, n=4):
    return int.from_bytes(b[o:o + n], 'little')
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def csum(b):
    return (sum(b[:4]) + sum(b[5:16])) & 0xFF
def good(b):
    n = le(b, 10, 2)
    return csum(b) == b[4] and 16 + n <= len(b) and crc(b[16:16 + n]) == le(b, 8, 2)
# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def holds(f):
    return ('avdp', 0, 2, lambda i: 2 if f(i) else 0)
def sealed(loc, at=0):      # tag checksum and descriptor CRC
    return holds(lambda i: good(i.get(loc)[at:]))

def md(i, n):               # block n of partition 0
    return i.block(i.pstart(0) + n)
def last(i):
    return le(i.get('pd'), 192) - 1
def bitfree(i, n):          # block n free in partition 0's space bitmap (block 0)
    return md(i, 0)[24 + n // 8] >> (n % 8) & 1
# the record's edits as raw bytes: they start from copies of the base's blocks and reuse its bytes (copy, move, per-base L)
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --media-type=hd --udfrev=0x0201 --blocksize=2048 img.img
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
assert bs == 2048 and le(pd + 68) == 0 and le(lvd + 252) == 1 and rootlbn() == 3, 'base layout differs from the record'
v = lvid() * bs
saved = bytes(d[v + 88:v + 134])
copy(1, 32); copy(3, 33)
for n in (1, 2, L - 1): copy(33, n)
copy(0, 3)
MAP = bytes.fromhex('02400000002a554446204d6574616461746120506172746974696f6e500204050000000001000000010000000000000002000000200000002000000000000000')
for at in (16, 24):                              # main and reserve copies
    o = vds(6, at)
    d[o + 446:o + 510] = MAP; put(o + 446 + 44, L - 1)
    put(o + 10, 494, 2); put(o + 240, 0x0250, 2); put(o + 252, 0); put(o + 256, 1, 2); put(o + 264, 70); put(o + 268, 2)
    seal(o)
    u = vds(4, at); put(u + 44, 0x0250, 2); seal(u)
f = pb(32)
put(f + 12, 0); put(f + 404, 1); put(f + 408, 1, 2); put(f + 440, 0x0250, 2); d[f + 464:f + 480] = bytes(16); seal(f)
r = pb(33)
assert le(r + 208) == 0, 'the root EFE has extended attributes'
put(r + 12, 1); put(r + 228, 1); put(r + 240, 1); put(r + 244, 1, 2); seal(r + 216); seal(r)
for n, ftype, info, rec, adlen, adpos in ((1, 250, 65536, 32, 65536, 32), (L - 1, 251, 65536, 32, 65536, 32), (2, 252, 28, 1, 28, 3)):
    o = pb(n)
    put(o + 12, n); put(o + 10, 208, 2); d[o + 27] = ftype; put(o + 34, le(o + 34, 2) & ~7, 2); put(o + 48, 0, 2)
    put(o + 56, info, 8); put(o + 64, info, 8); put(o + 72, rec, 8); put(o + 200, 0, 8); put(o + 212, 8)
    put(o + 216, adlen); put(o + 220, adpos); d[o + 224:o + 256] = bytes(32)
    seal(o)
m = pb(3)
put(m + 12, 3); put(m + 10, 8, 2); put(m + 16, 32); put(m + 20, 4); d[m + 24:m + 28] = bytes.fromhex('fcffffff'); seal(m)
s = pb(0)                                        # the record's offsets 4 and 220 count from the bitmap, byte 24
d[s + 28:s + 32] = bytes(4); d[s + 24 + (L - 1) // 8] &= ~(1 << (L - 1) % 8) & 0xFF; seal(s)
free0, size0 = le(v + 80), le(v + 84)
put(v + 72, 2); put(v + 80, free0 - 33); put(v + 84, 30); put(v + 88, size0); put(v + 92, 32)
d[v + 96:v + 142] = saved
for off in (136, 138, 140): put(v + off, 0x0250, 2)
put(v + 10, 126, 2); seal(v)

save()
PYEOF
'''

CHECKS = [
    ('lvd', 446, 44, bytes.fromhex('02400000002a554446204d6574616461746120506172746974696f6e50020405000000000100000001000000')),
    ('lvd', 490, 4, lambda i: last(i)),
    ('lvd', 494, 16, bytes.fromhex('02000000200000002000000000000000')),
    ('lvd', 10, 2, 494),
    ('lvd', 240, 2, 592),
    ('lvd', 252, 4, 0),
    ('lvd', 256, 2, 1),
    ('lvd', 264, 4, 70),
    ('lvd', 268, 4, 2),
    sealed('lvd'),
    ('rvds:6', 446, 44, bytes.fromhex('02400000002a554446204d6574616461746120506172746974696f6e50020405000000000100000001000000')),
    ('rvds:6', 490, 4, lambda i: last(i)),
    ('rvds:6', 494, 16, bytes.fromhex('02000000200000002000000000000000')),
    ('rvds:6', 10, 2, 494),
    ('rvds:6', 240, 2, 592),
    ('rvds:6', 252, 4, 0),
    ('rvds:6', 256, 2, 1),
    ('rvds:6', 264, 4, 70),
    ('rvds:6', 268, 4, 2),
    sealed('rvds:6'),
    ('vds:4', 44, 2, 592),
    sealed('vds:4'),
    ('rvds:4', 44, 2, 592),
    sealed('rvds:4'),
    holds(lambda i: le(md(i, 32), 0, 2) == 256 and good(md(i, 32))),
    holds(lambda i: le(md(i, 32), 12) == 0),
    holds(lambda i: le(md(i, 32), 404) == 1 and le(md(i, 32), 408, 2) == 1),
    holds(lambda i: le(md(i, 32), 440, 2) == 0x0250),
    holds(lambda i: md(i, 32)[464:480] == bytes(16)),
    holds(lambda i: le(md(i, 33), 0, 2) == 266 and good(md(i, 33))),
    holds(lambda i: le(md(i, 33), 12) == 1),
    holds(lambda i: le(md(i, 33), 228) == 1 and good(md(i, 33)[216:])),
    holds(lambda i: le(md(i, 33), 240) == 1 and le(md(i, 33), 244, 2) == 1),
    holds(lambda i: le(md(i, 1), 0, 2) == 266 and good(md(i, 1))),
    holds(lambda i: le(md(i, 1), 12) == 1),
    holds(lambda i: le(md(i, 1), 10, 2) == 208),
    holds(lambda i: md(i, 1)[27] == 250),
    holds(lambda i: le(md(i, 1), 34, 2) & 7 == 0),
    holds(lambda i: le(md(i, 1), 48, 2) == 0),
    holds(lambda i: le(md(i, 1), 56, 8) == 65536),
    holds(lambda i: le(md(i, 1), 64, 8) == 65536),
    holds(lambda i: le(md(i, 1), 72, 8) == 32),
    holds(lambda i: le(md(i, 1), 200, 8) == 0),
    holds(lambda i: le(md(i, 1), 212) == 8),
    holds(lambda i: le(md(i, 1), 216) == 65536 and le(md(i, 1), 220) == 32),
    holds(lambda i: md(i, 1)[224:256] == bytes(32)),
    holds(lambda i: le(md(i, last(i)), 0, 2) == 266 and good(md(i, last(i)))),
    holds(lambda i: le(md(i, last(i)), 12) == last(i)),
    holds(lambda i: le(md(i, last(i)), 10, 2) == 208),
    holds(lambda i: md(i, last(i))[27] == 251),
    holds(lambda i: le(md(i, last(i)), 34, 2) & 7 == 0),
    holds(lambda i: le(md(i, last(i)), 48, 2) == 0),
    holds(lambda i: le(md(i, last(i)), 56, 8) == 65536),
    holds(lambda i: le(md(i, last(i)), 64, 8) == 65536),
    holds(lambda i: le(md(i, last(i)), 72, 8) == 32),
    holds(lambda i: le(md(i, last(i)), 200, 8) == 0),
    holds(lambda i: le(md(i, last(i)), 212) == 8),
    holds(lambda i: le(md(i, last(i)), 216) == 65536 and le(md(i, last(i)), 220) == 32),
    holds(lambda i: md(i, last(i))[224:256] == bytes(32)),
    holds(lambda i: le(md(i, 2), 0, 2) == 266 and good(md(i, 2))),
    holds(lambda i: le(md(i, 2), 12) == 2),
    holds(lambda i: le(md(i, 2), 10, 2) == 208),
    holds(lambda i: md(i, 2)[27] == 252),
    holds(lambda i: le(md(i, 2), 34, 2) & 7 == 0),
    holds(lambda i: le(md(i, 2), 48, 2) == 0),
    holds(lambda i: le(md(i, 2), 56, 8) == 28),
    holds(lambda i: le(md(i, 2), 64, 8) == 28),
    holds(lambda i: le(md(i, 2), 72, 8) == 1),
    holds(lambda i: le(md(i, 2), 200, 8) == 0),
    holds(lambda i: le(md(i, 2), 212) == 8),
    holds(lambda i: le(md(i, 2), 216) == 28 and le(md(i, 2), 220) == 3),
    holds(lambda i: md(i, 2)[224:256] == bytes(32)),
    holds(lambda i: le(md(i, 3), 0, 2) == 264 and good(md(i, 3))),
    holds(lambda i: le(md(i, 3), 12) == 3 and le(md(i, 3), 10, 2) == 8),
    holds(lambda i: le(md(i, 3), 16) == 32 and le(md(i, 3), 20) == 4),
    holds(lambda i: md(i, 3)[24:28] == bytes.fromhex('fcffffff')),
    holds(lambda i: md(i, 0)[28:32] == bytes(4)),
    holds(lambda i: not bitfree(i, last(i))),
    sealed('sbd'),
    ('lvid', 72, 4, 2),
    ('lvid', 80, 4, lambda i: sum(bitfree(i, n) for n in range(last(i) + 1))),
    ('lvid', 84, 4, 30),
    ('lvid', 88, 4, lambda i: last(i) + 1),
    ('lvid', 92, 4, 32),
    ('lvid', 97, 12, b'*Linux UDFFS'),
    ('lvid', 136, 2, 592),
    ('lvid', 138, 2, 592),
    ('lvid', 140, 2, 592),
    ('lvid', 10, 2, 126),
    sealed('lvid'),
    ('pd', 192, 4, 1768),
    holds(lambda i: i.bs == 2048),
]
