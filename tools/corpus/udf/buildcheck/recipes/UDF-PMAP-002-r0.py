CASE = 'UDF-PMAP-002'; ROUTE = 0
# Base: UDF-PMAP-001 recipe HOST. Edits repeated on the reserve copy.
# The second PD copies the first one's range (the record's choice).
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
# the second PD takes the terminator's block, the terminator moves one on (both sequences)
for res in (False, True):
    pd, td = vds(5, res), vds(8, res)
    new = bytearray(d[pd:pd + BS]); term = bytes(d[td:td + BS])
    put(td + BS, term); put(td + BS + 12, td // BS + 1); retag(td + BS)
    put(td, bytes(new)); put(td + 22, 1, 2); put(td + 12, td // BS); put(td + 16, 6); retag(td)
done()
EOF
'''
EDITS = [
    {'structure': 'logicalVolDesc (main and reserve)', 'field': 'mapTableLength', 'offset': 264, 'size': 4,
     'value': 12, 'at': 'both:lvd'},
    {'structure': 'logicalVolDesc (main and reserve)', 'field': 'numPartitionMaps', 'offset': 268, 'size': 4,
     'value': 2, 'at': 'both:lvd'},
    {'structure': 'logicalVolDesc (main and reserve)', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2,
     'value': 436, 'at': 'both:lvd'},
    {'structure': 'logicalVolDesc (main and reserve)', 'field': 'partition map 1', 'offset': 446, 'size': 6,
     'value': b'\x01\x06\x01\x00\x01\x00', 'at': 'both:lvd'},
]
CHECKSUM = 'recompute'
CHECKS = [
    ('lvd', 264, 4, 12), ('lvd', 268, 4, 2), ('lvd', 10, 2, 436),
    ('lvd', 440, 6, bytes([1, 6, 1, 0, 0, 0])), ('lvd', 446, 6, bytes([1, 6, 1, 0, 1, 0])),
    ('rvds:6', 264, 4, 12), ('rvds:6', 268, 4, 2), ('rvds:6', 446, 6, bytes([1, 6, 1, 0, 1, 0])),
    good('vds:6'), good('rvds:6'),
    ok(lambda i: [le(b, 22, 2) for _, b in seq(i) if le(b, 0, 2) == 5] == [0, 1]),
    ok(lambda i: [le(b, 22, 2) for _, b in seq(i, True) if le(b, 0, 2) == 5] == [0, 1]),
    ok(lambda i: all(sealed(b) and le(b, 12) == n for r in (False, True) for n, b in seq(i, r) if le(b, 0, 2) in (5, 8))),
    ok(lambda i: le(seq(i)[-1][1], 0, 2) == 8),
    ok(lambda i: [(le(b, 16), b[184:196]) for _, b in seq(i) if le(b, 0, 2) == 5][1] == (6, i.get('pd')[184:196])),
]
