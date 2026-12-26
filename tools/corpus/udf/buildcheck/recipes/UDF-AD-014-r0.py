CASE = 'UDF-AD-014'; ROUTE = 0
# base: UDF-META-001 (its field-edit route, built here: no recipe for it in recipes/), then /file
# the record offsets of the two bitmap edits on partition 0 count from the bitmap (descriptor byte 24)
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
def md(i, n): return blk(i, n)          # partition 0 block n
def last(i): return le(i.get('pd')[192:196]) - 1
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

assert isfree(4) and isfree(5), 'blocks 4 and 5 are not free'
copy(33, 34)
o = pb(34)
for off, size, val in ((12, 4, 2), (10, 2, 216), (27, 1, 5), (48, 2, 1), (56, 8, 4096), (64, 8, 4096), (72, 8, 2), (200, 8, 16),
                       (212, 4, 16)):
    put(o + off, val, size)
put(o + 34, le(o + 34, 2) & ~7 | 1, 2)
d[o + 216:o + 232] = bytes.fromhex('00100000040000000000000000000000'); d[o + 232:o + 256] = bytes(24)
r = pb(33)
serial = le(r + 222, 2)
d[r + 256:r + 260] = bytes.fromhex('01010300'); d[r + 261] = 0; put(r + 262, serial, 2); put(r + 266, 28, 2); put(r + 268, 1)
d[r + 272:r + 300] = bytes.fromhex('010000050008000002000000010000001000000000000866696c6500')
put(r + 56, 84, 8); put(r + 64, 84, 8); put(r + 212, 84); put(r + 10, 284, 2)
d[pb(4):pb(4) + 8] = bytes.fromhex('5544462066696c65')
s = pb(0); d[s + 24] &= ~0x30 & 0xFF; seal(s)          # record offset 0: first byte of the bitmap (descriptor byte 24)
m = pb(3); d[m + 24:m + 28] = bytes.fromhex('f8ffffff'); seal(m)
v = lvid() * bs
put(v + 80, le(v + 80) - 2); put(v + 84, 29); put(v + 128, 1); put(v + 40, 17, 8); seal(v)
seal(r + 256); seal(r); seal(o)
save()
PYEOF
'''
CHECKS = [
    ('pmap:0', 0, 1, 1),
    ('pmap:1', 0, 1, 2),
    ('pmap:1', 5, 23, b'*UDF Metadata Partition'),
    ('lvd', 268, 4, 2),
    ('lvd', 240, 2, 0x0250),
    *sealed('lvd'),
    *sealed('lvid'),
    holds(lambda i: le(md(i, 34)[0:2]) == 266 and good(md(i, 34)) and le(md(i, 34)[12:16]) == 2 and md(i, 34)[27] == 5),
    holds(lambda i: le(md(i, 34)[34:36]) & 7 == 1 and le(md(i, 34)[212:216]) == 16),     # one long_ad
    holds(lambda i: md(i, 34)[216:232] == bytes.fromhex('00100000040000000000000000000000')),     # 4096 bytes, block 4, partition 0
    holds(lambda i: le(md(i, 34)[56:64]) == 4096 and le(md(i, 34)[64:72]) == 4096 and le(md(i, 34)[72:80]) == 2),
    holds(lambda i: le(md(i, 34)[48:50]) == 1 and le(md(i, 34)[200:208]) == 16),
    holds(lambda i: good(md(i, 33)) and le(md(i, 33)[56:64]) == 84 and le(md(i, 33)[212:216]) == 84),
    holds(lambda i: good(md(i, 33)[256:300]) and le(md(i, 33)[280:284]) == 2 and le(md(i, 33)[284:286]) == 1),     # FID: block 2, map 1
    holds(lambda i: md(i, 33)[294:299] == b'\x08file'),
    holds(lambda i: md(i, 4)[:8] == b'UDF file'),
    holds(lambda i: md(i, 0)[24] & 0x30 == 0 and good(md(i, 0))),     # blocks 4, 5 used
    holds(lambda i: good(md(i, 3)) and md(i, 3)[24:28] == bytes.fromhex('f8ffffff')),
    ('lvid', 40, 8, 17),
    ('lvid', 84, 4, 29),
    ('lvid', 128, 4, 1),
]
