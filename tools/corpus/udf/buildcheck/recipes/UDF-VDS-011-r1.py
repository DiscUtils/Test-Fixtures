CASE = 'UDF-VDS-011'; ROUTE = 1
# 3072 blocks (the record choice): main VDS at block 96, a reserve VDS exists
# the value (correct checksum XOR 0xFF) depends on the base: raw byte in HOST, checksum left stale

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
HOST = r'''
$MKUDFFS --new-file img.img 3072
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
def save(): open('img.img', 'r+b').write(d)
o = vds(1); assert o == 96 * bs
d[o + 4] ^= 0xFF
save()
PYEOF
'''
CHECKS = [
    ('seq:0', 0, 2, 1),
    ('seq:0', 12, 4, 96),
    ('rseq:0', 0, 2, 1),
    ('seq:0', 4, 1, lambda i: csum(i.get('seq:0')) ^ 0xFF),
    ('seq:0', 8, 2, lambda i: crc(i.get('seq:0')[16:16 + le(i.get('seq:0')[10:12])])),
    *tags('rseq:0'),
]
