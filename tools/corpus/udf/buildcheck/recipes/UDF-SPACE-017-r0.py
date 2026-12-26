CASE = 'UDF-SPACE-017'; ROUTE = 0
# base UDF-SPACE-002 (the HOST of its recipe)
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
truncate -s 8M img.img; $MKUDFFS --media-type=hd --space=unalloctable img.img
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
u = P(le(vds(5) + 60))
assert le(u, 2) == 263 and le(u + 36) == 8
word, pos = le(u + 40), le(u + 44)
assert word >> 30 == 1
put(u + 34, 1, 2)
put(u + 36, 16)
put(u + 40, struct.pack('<IIH6x', 0x40000000 | (word & 0x3FFFFFFF), pos, 0))
put(u + 10, 40, 2)
retag(u)
save()
PYEOF
'''
def use(i):
    return i.block(le(i.get('pd'), 188) + le(i.get('pd'), 60))
CHECKS = [ok(lambda i: le(use(i), 0, 2) == 263 and good(use(i))),
          ok(lambda i: le(use(i), 34, 2) == 1 and le(use(i), 36) == 16 and le(use(i), 10, 2) == 40),
          ok(lambda i: le(use(i), 40) >> 30 == 1 and le(use(i), 40) & 0x3FFFFFFF > 0 and (le(use(i), 40) & 0x3FFFFFFF) % i.bs == 0),
          ok(lambda i: 0 < le(use(i), 44) < le(i.get('pd'), 192) and use(i)[48:56] == bytes(8))]
