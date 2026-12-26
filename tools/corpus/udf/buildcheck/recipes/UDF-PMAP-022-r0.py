CASE = 'UDF-PMAP-022'; ROUTE = 0
# Base: UDF-PMAP-013 recipe HOST. All in HOST: the map bytes moved are the base's. Main sequence only (the record names no
# reserve copy). The partition reference in the VAT file entry's ICB is left (not enumerated by the record).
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
$MKUDFFS --vat --new-file img.img 4096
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
for res in (False,):
    o = vds(6, res)
    t1, virt = bytes(d[o + 440:o + 446]), bytes(d[o + 446:o + 510])
    put(o + 440, virt); put(o + 504, t1); put(o + 256, 0, 2); retag(o)
for n in range(S, len(d) // BS):
    o = n * BS
    if le(o, 2) == 256 and (sum(d[o:o + 4]) + sum(d[o + 5:o + 16])) & 255 == d[o + 4]:
        put(o + 408, 0, 2); retag(o)
    elif le(o, 2) in (261, 266) and d[o + 27] == 4 and le(o + 34, 2) & 7 == 3:
        a = o + (176 if le(o, 2) == 261 else 216)
        p = a + le(a - 8)
        assert le(p, 2) == 257
        put(p + 28, 0, 2); retag(p); retag(o)
done()
EOF
'''
CHECKS = [
    ('pmap:0', 0, 2, b'\x02\x40'), ('pmap:0', 5, 22, b'*UDF Virtual Partition'), ('pmap:0', 38, 2, 0),
    ('pmap:1', 0, 6, bytes([1, 6, 1, 0, 0, 0])), ('lvd', 256, 2, 0), ('lvd', 268, 4, 2), good('vds:6'),
    ('fsd', 408, 2, 0), good('fsd'),
    ok(lambda i: all(le(raw, 28, 2) == 0 and sealed(raw) for _, _, raw in i.fids(*i.lookup('')))),
    ok(lambda i: sealed(i.lookup('')[0])),
]
