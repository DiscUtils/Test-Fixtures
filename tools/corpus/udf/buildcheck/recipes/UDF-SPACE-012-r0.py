CASE = 'UDF-SPACE-012'; ROUTE = 0
# Base: UDF-SPACE-010 recipe HOST. img: blocksize - 24 = 2024, the exact fill.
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
HOST = '$MKUDFFS --blocksize=2048 --media-type=hd --space=unallocbitmap --new-file img.img 4096'
EDITS = [
    {'structure': 'spaceBitmapDesc of partition 0', 'field': 'numOfBytes', 'offset': 20, 'size': 4,
     'value': 2024, 'at': 'space:unalloc_bitmap'},
]
# the record has both forms, exact fill (2024) and one byte past the block: 2025 in image v2025
VALUES = (2025,)
HOST += ''.join('\ncp img.img v%d.img' % v for v in VALUES)
EDITS += [dict(e, value=v, image='v%d' % v) for v in VALUES for e in EDITS]
CHECKSUM = 'recompute'
CHECKS = [
    ('sbd', 20, 4, 2024), ('sbd', 0, 2, 264), good('sbd'), ('lvd', 212, 4, 2048),
    ('sbd', 16, 4, lambda i: le(i.get('pd'), 192)),
    ok(lambda i: 24 + le(i.get('sbd'), 20) == i.bs),
]
CHECKS += [('v2025!sbd', 20, 4, 2025), ('v2025!sbd', 0, 2, 264), ('v2025!lvd', 212, 4, 2048)]
CHECKS += [('v2025!' + c[0], *c[1:]) for c in [good('sbd'), ok(lambda i: 24 + le(i.get('sbd'), 20) == i.bs + 1)]]
