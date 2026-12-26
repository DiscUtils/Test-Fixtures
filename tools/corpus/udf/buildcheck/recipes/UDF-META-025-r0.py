CASE = 'UDF-META-025'; ROUTE = 0
# A, B, C = partition blocks 100, 101, 102 (the builder's free blocks). The record's edits are raw bytes on copies of the
# base's root entry, and several values come from the base: HOST makes them all and recomputes the tags
HOST = r'''
$MKUDFFS --media-type=bdr --udfrev=0x0260 --blocksize=2048 --minblocks=2048 img.img 2048
python3 -I - <<'PY'
d = bytearray(open('img.img', 'rb').read())
B = 2048
def le(o, n=4): return int.from_bytes(d[o:o + n], 'little')
def put(o, v, n=4): d[o:o + n] = v.to_bytes(n, 'little')
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def seal(o):
    put(o + 8, crc(d[o + 16:o + 16 + le(o + 10, 2)]), 2)
    d[o + 4] = (sum(d[o:o + 4]) + sum(d[o + 5:o + 16])) & 0xFF
a = 256 * B
def vds(t, at=16):
    return next(o for o in ((le(a + at + 4) + n) * B for n in range(16)) if le(o, 2) == t)
pd, lvd = vds(5), vds(6)
P = le(pd + 188)
fe = max(o for o in range(0, len(d), B) if le(o, 2) == 266 and d[o + 27] == 248)
assert le(fe + 208) == 0
vat = fe + 216
root = (P + le(vat + le(vat, 2) + 4)) * B
assert le(root, 2) == 266 and d[root + 27] == 4, 'VAT entry 1 is not the root directory'
A, Bm, C = 100, 101, 102
assert all(not any(d[(P + n) * B:(P + n + 1) * B]) for n in (A, Bm, C)) and (P + C) * B < fe
for blk, ftype in ((A, 250), (Bm, 251)):
    o = (P + blk) * B
    d[o:o + B] = d[root:root + B]
    put(o + 12, blk); d[o + 27] = ftype; put(o + 34, 0, 2); put(o + 48, 0, 2)
    put(o + 56, 2048, 8); put(o + 64, 2048, 8); put(o + 72, 1, 8)
    d[o + 152:o + 168] = bytes(16); put(o + 200, 0, 8); put(o + 208, 0); put(o + 212, 8)
    d[o + 216:o + B] = bytes(B - 216)
    put(o + 216, 2048); put(o + 220, C); put(o + 10, 208, 2)
    seal(o)
MAP = bytes.fromhex('02400000002a554446204d6574616461746120506172746974696f6e6002000000000000')
MAP += b''.join(v.to_bytes(n, 'little') for v, n in ((1, 2), (0, 2), (A, 4), (Bm, 4), (0xFFFFFFFF, 4), (1, 4), (1, 2), (0, 6)))
assert len(MAP) == 64
for at in (16, 24):
    o = vds(6, at)
    assert le(o + 264) == 70 and le(o + 268) == 2
    put(o + 268, 3); put(o + 264, 134); d[o + 510:o + 574] = MAP; put(o + 10, le(o + 10, 2) + 64, 2)
    seal(o)
v = le(lvd + 436) * B
while le(v + B, 2) == 9: v += B
assert le(v + 72) == 2
free, size, use = [le(v + 80), le(v + 84)], [le(v + 88), le(v + 92)], bytes(d[v + 96:v + 142])
put(v + 72, 3)
d[v + 80:v + 150] = b''.join(x.to_bytes(4, 'little') for x in free + [0] + size + [1]) + use
put(v + 10, 134, 2); seal(v)
open('img.img', 'wb').write(d)
PY
'''

def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')
def whole(b):
    return b[4] == (sum(b[:4]) + sum(b[5:16])) & 0xFF and le(b, 8, 2) == crc(b[16:16 + le(b, 10, 2)])
def holds(cond):
    # a claim no single field holds: the anchor's tag identifier 2 when true, 0xFFFF expected when false
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0xFFFF)
def pb(i, n):
    return i.block(i.pstart(0) + n)
CHECKS = [('lvd', 268, 4, 3), ('lvd', 264, 4, 134), ('lvd', 10, 2, 558), ('rvds:6', 268, 4, 3), ('rvds:6', 10, 2, 558),
    ('pmap:1', 5, 22, b'*UDF Virtual Partition'),
    ('pmap:2', 0, 2, b'\x02\x40'), ('pmap:2', 5, 23, b'*UDF Metadata Partition'), ('pmap:2', 28, 2, 0x0260),
    ('pmap:2', 36, 2, 1), ('pmap:2', 38, 2, 0), ('pmap:2', 40, 4, 100), ('pmap:2', 44, 4, 101), ('pmap:2', 48, 4, 0xFFFFFFFF),
    ('pmap:2', 52, 4, 1), ('pmap:2', 56, 2, 1), ('pmap:2', 58, 6, bytes(6)),
    holds(lambda i: whole(i.get('lvd')) and whole(i.get('rvds:6')) and whole(i.get('lvid'))),
    ('lvid', 72, 4, 3), ('lvid', 88, 4, 0), ('lvid', 100, 4, 1), ('lvid', 10, 2, 134), ('lvid', 105, 12, b'*Linux UDFFS'),
    holds(lambda i: not any(pb(i, 102)))]
for n, ftype in ((100, 250), (101, 251)):
    CHECKS += [holds(lambda i, n=n, f=f: f(pb(i, n))) for f in (
        lambda b: le(b, 0, 2) == 266 and whole(b), lambda b, ftype=ftype: b[27] == ftype,
        lambda b: le(b, 34, 2) == 0 and le(b, 48, 2) == 0, lambda b: le(b, 56, 8) == 2048 and le(b, 72, 8) == 1,
        lambda b: le(b, 212) == 8 and le(b, 216) == 2048 and le(b, 220) == 102, lambda b: le(b, 10, 2) == 208)]
    CHECKS.append(holds(lambda i, n=n: le(pb(i, n), 12) == n))
