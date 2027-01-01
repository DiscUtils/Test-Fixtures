CASE = 'UDF-VAL-METAPART-004'; ROUTE = 0
# base UDF-BASE-012 (itself on UDF-VAL-METAPART-001): the HOST of edits-03 UDF-BASE-012-r0; its two edits write what the base holds
# DOUBT the record takes the sparing table offsets from memory of the struct; written as the record gives them
def le(b, o=0, n=4):
    return int.from_bytes(b[o:o + n], 'little')
def crc16(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def good(b):
    """tag checksum and descriptor CRC of the descriptor at b[0] are right"""
    n = le(b, 10, 2)
    return (sum(b[:4]) + sum(b[5:16])) & 0xFF == b[4] and 16 + n <= len(b) and crc16(b[16:16 + n]) == le(b, 8, 2)
# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def ok(cond, img=''):
    return (img + 'avdp', 0, 2, lambda i: 2 if cond(i) else 0)
def sealed(loc, at=0, img=''):
    return ok(lambda i: good(i.get(loc)[at:]), img)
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
python3 -I - <<'PYEOF'
import struct
NAME = 'img.img'
d = bytearray(open(NAME, 'rb').read())
def le(o, n=4): return int.from_bytes(d[o:o + n], 'little')
def put(o, v, n=4):
    v = v.to_bytes(n, 'little') if isinstance(v, int) else v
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
BS = next(b for b in (512, 1024, 2048, 4096) if le(256 * b, 2) == 2 and le(256 * b + 12) == 256)
def vds(t, at=16):
    a = 256 * BS
    n, loc = le(a + at) // BS, le(a + at + 4)
    return next(b * BS for b in range(loc, loc + n) if le(b * BS, 2) == t)
def P(n): return (le(vds(5) + 188) + n) * BS
def LVID(): return le(vds(6) + 436) * BS
def rootfe(): return P(le(P(le(vds(6) + 252)) + 404))
def save(name=NAME): open(name, 'wb').write(d)
T, M = 160, 192     # both before the partition, in no extent: after the LVID extent, below the anchor at 256
assert le(vds(5) + 188) > 223 and not any(d[T * BS:(T + 1) * BS]) and not any(d[M * BS:(M + 32) * BS]), 'chosen sectors are used'
m = bytearray(64)
m[0:2] = bytes.fromhex('0240')
m[5:28] = b'*UDF Sparable Partition'
m[28:30] = struct.pack('<H', 0x0250)
m[36:40] = struct.pack('<HH', 1, 0)
m[40:44] = struct.pack('<HBB', 32, 1, 0)
m[44:52] = struct.pack('<II', 512, T)
for at in (16, 24):
    o = vds(6, at)
    meta = bytes(d[o + 446:o + 510])
    put(o + 440, bytes(m))
    put(o + 504, meta)
    put(o + 264, 128)
    put(o + 10, le(o + 10, 2) + 58, 2)
    retag(o)
t = T * BS
put(t, bytes(BS))
put(t + 2, 3, 2); put(t + 10, 48, 2); put(t + 12, T)
put(t + 17, b'*UDF Sparing Table')
put(t + 48, 1, 2); put(t + 52, 0)
put(t + 56, 0xFFFFFFFF); put(t + 60, M)
retag(t)
save()
PYEOF
'''
def T(i):
    return 160
CHECKS = [('lvd', 212, 4, 2048), ('lvd', 264, 4, 128), ('lvd', 268, 4, 2), ('lvd', 10, 2, 552), sealed('lvd'), sealed('rvds:6'),
          ('rvds:6', 440, 128, lambda i: i.get('lvd')[440:568]),
          ('pmap:0', 0, 2, b'\x02\x40'), ('pmap:0', 5, 23, b'*UDF Sparable Partition'), ('pmap:0', 28, 2, 0x0250), ('pmap:0', 36, 2, 1),
          ('pmap:0', 38, 2, 0), ('pmap:0', 40, 2, 32), ('pmap:0', 42, 1, 1), ('pmap:0', 44, 4, 512), ('pmap:0', 48, 4, T),
          ('pmap:1', 0, 2, b'\x02\x40'), ('pmap:1', 5, 23, b'*UDF Metadata Partition'), ('pmap:1', 38, 2, 0),
          ('st:0', 0, 2, 0), ('st:0', 2, 2, 3), ('st:0', 10, 2, 48), ('st:0', 12, 4, T), ('st:0', 17, 18, b'*UDF Sparing Table'),
          ('st:0', 48, 2, 1), ('st:0', 52, 4, 0), ('st:0', 56, 4, 0xFFFFFFFF), ('st:0', 60, 4, 192),
          sealed('st:0')]
