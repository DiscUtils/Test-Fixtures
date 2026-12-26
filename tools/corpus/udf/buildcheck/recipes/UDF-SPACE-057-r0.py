CASE = 'UDF-SPACE-057'; ROUTE = 0
# Base: UDF-SPACE-002 recipe HOST. Every value is derived from the base's extent (L, P): done in HOST.
def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')
def crc16(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def sealed(b):
    """tag checksum and descriptor CRC of the descriptor at b[0] are right"""
    n = le(b, 10, 2)
    return (sum(b[:4]) + sum(b[5:16])) & 0xFF == b[4] and 16 + n <= len(b) and crc16(b[16:16 + n]) == le(b, 8, 2)
# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def ok(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0)
def good(loc):
    return ok(lambda i: sealed(i.get(loc)))
def pst(i):
    return le(i.get('pd'), 188)
def pb(i, n):
    """block n of the (type 1) partition"""
    return i.block(pst(i) + n)
def seq(i, reserve=False):
    """[(block, descriptor)] of a volume descriptor sequence, up to the terminator"""
    a, out = i.avdp(), []
    n = le(a, 28 if reserve else 20)
    while len(out) < 16:
        b = i.block(n)
        out.append((n, b))
        if le(b, 0, 2) in (0, 8):
            break
        n += 1
    return out
def use(i):
    return pb(i, le(i.get('pd'), 60))
HOST = r'''
truncate -s 8M img.img; $MKUDFFS --media-type=hd --space=unalloctable img.img
python3 -I - <<'EOF'
def le(o, n=4):
    return int.from_bytes(d[o:o + n], 'little')
def put(o, v, n=4):
    v = v.to_bytes(n, 'little') if isinstance(v, int) else v
    d[o:o + len(v)] = v
def crc16(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def retag(o):
    put(o + 8, crc16(d[o + 16:o + 16 + le(o + 10, 2)]), 2)
    d[o + 4] = (sum(d[o:o + 4]) + sum(d[o + 5:o + 16])) & 0xFF
f = open('img.img', 'r+b'); d = bytearray(f.read())
BS = next(b for b in (512, 1024, 2048, 4096) if le(256 * b, 2) == 2 and le(256 * b + 12) == 256)
def vds(t, reserve=False):
    n = le(256 * BS + (28 if reserve else 20))
    for n in range(n, n + 16):
        if le(n * BS, 2) == t:
            return n * BS
    raise SystemExit('no descriptor %d' % t)
def P(n):
    return (le(vds(5) + 188) + n) * BS
def LVID():
    return le(vds(6) + 436) * BS
def done():
    f.seek(0); f.write(d); f.close()
o = P(le(vds(5) + 60))
assert le(o + 36) == 8, 'base table has more than one short_ad'
L, Q = le(o + 40) & 0x3FFFFFFF, le(o + 44)
H = (L // BS // 2) * BS
put(o + 10, le(o + 10, 2) + 8, 2); put(o + 36, 16)
put(o + 40, 0x40000000 | (L - H)); put(o + 44, Q + H // BS); put(o + 48, 0x40000000 | H); put(o + 52, Q); retag(o)
v = LVID(); put(v + 80, 0); retag(v)
done()
EOF
'''
CHECKS = [
    ok(lambda i: le(use(i), 36) == 16 and le(use(i), 10, 2) == 40 and sealed(use(i))),
    ok(lambda i: le(use(i), 44) > le(use(i), 52)),                                # later half listed first
    ok(lambda i: le(use(i), 40) >> 30 == 1 and le(use(i), 48) >> 30 == 1),
    ok(lambda i: le(use(i), 44) == le(use(i), 52) + (le(use(i), 48) & 0x3FFFFFFF) // i.bs),
    ok(lambda i: (le(use(i), 48) & 0x3FFFFFFF) == ((le(use(i), 40) + le(use(i), 48) - 0x80000000) // i.bs // 2) * i.bs),
    ('lvid', 80, 4, 0), good('lvid'),
]
