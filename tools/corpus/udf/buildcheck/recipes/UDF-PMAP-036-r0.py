CASE = 'UDF-PMAP-036'; ROUTE = 0
# Base: UDF-PMAP-001 recipe HOST. Edits repeated on the reserve copy.
# S (the base start) is read by HOST from the base: every value is relative to it. The bitmap bits and partitionLength
# stay (the record names neither).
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
HOST = r'''
$MKUDFFS --media-type=hd --new-file img.img 8192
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
S, L = le(vds(5) + 188), le(vds(5) + 192)
found = []
for n in range(L):
    o = (S + n) * BS
    if le(o, 2) in (256, 261, 264, 266) and le(o + 12) == n and (sum(d[o:o + 4]) + sum(d[o + 5:o + 16])) & 255 == d[o + 4]:
        found.append(o)
def add(o):
    put(o, le(o) + S)
for o in found:
    t = le(o, 2)
    if t == 256:
        add(o + 404)
        if le(o + 464):
            add(o + 468)
    if t in (261, 266):
        base = 176 if t == 261 else 216
        lea, lad, form = le(o + base - 8), le(o + base - 4), le(o + 34, 2) & 7
        if lea and le(o + base, 2) == 262:
            add(o + base + 12); retag(o + base)
        ea = o + (112 if t == 261 else 136)
        if le(ea):
            add(ea + 4)
        if t == 266 and le(o + 152):
            add(o + 156)
        a = o + base + lea
        if form == 3 and d[o + 27] == 4:
            p = a
            while p + 38 <= a + lad:
                size = (38 + d[p + 19] + le(p + 36, 2) + 3) & ~3
                if le(p + 20):
                    add(p + 24)
                add(p + 12); retag(p); p += size
        elif form in (0, 1):
            if d[o + 27] == 4:
                raise SystemExit('a directory outside its ICB: not handled')
            for p in range(a, a + lad, 8 if form == 0 else 16):
                if le(p) & 0x3FFFFFFF:
                    add(p + 4)
    add(o + 12)
    retag(o)
for res in (False, True):
    o = vds(5, res)
    put(o + 188, 0)
    if le(o + 64):
        add(o + 68)
    retag(o)
    o = vds(6, res); add(o + 252); retag(o)
done()
EOF
'''
CHECKS = [
    ('pd', 188, 4, 0), ('rvds:5', 188, 4, 0),
    ('lvd', 252, 4, ('ne', 0)), good('vds:5'), good('rvds:5'), good('vds:6'), good('rvds:6'),
    ok(lambda i: le(i.fsd(), 12) == le(i.get('lvd'), 252) and sealed(i.fsd())),
    ok(lambda i: le(i.lookup('')[0], 12) == le(i.fsd(), 404) and sealed(i.lookup('')[0])),
    ok(lambda i: all(sealed(raw) and le(raw, 12) == le(i.fsd(), 404) and i.entry(0, le(raw, 24)) is not None
                     and le(i.entry(0, le(raw, 24)), 12) == le(raw, 24) for _, _, raw in i.fids(*i.lookup('')))),
    ok(lambda i: le(i.get('sbd'), 0, 2) == 264 and le(i.get('sbd'), 12) == le(i.get('pd'), 68) and sealed(i.get('sbd'))),
]
