CASE = 'UDF-LVID-004'; ROUTE = 0
# base UDF-LVID-001 (the HOST of its recipe)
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
truncate -s 8M img.img; $MKUDFFS img.img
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
v = LVID()
X = v // BS
assert le(v, 2) == 9 and le(v + BS, 2) == 8 and le(vds(6) + 432) >= 3 * BS
c = v + 2 * BS
put(c, bytes(d[v:v + BS]))
put(c + 12, X + 2)
put(c + 32, 0)
put(c + 120, le(v + 120) + 5)
retag(c)
put(v + 32, BS); put(v + 36, X + 2)
retag(v)
save()
PYEOF
'''
def X(i):
    return le(i.get('lvd'), 436)
def cp(i):
    return i.block(X(i) + 2)
CHECKS = [('lvid', 32, 4, 512), ('lvid', 36, 4, lambda i: X(i) + 2), ('lvid', 12, 4, X), ('lvid', 120, 4, 0), sealed('lvid'),
          ok(lambda i: le(i.block(X(i) + 1), 0, 2) == 8 and le(i.get('lvd'), 432) >= 3 * i.bs),
          ok(lambda i: le(cp(i), 0, 2) == 9 and good(cp(i)) and le(cp(i), 12) == X(i) + 2),
          ok(lambda i: le(cp(i), 32) == 0 and le(cp(i), 120) == le(i.get('lvid'), 120) + 5)]
