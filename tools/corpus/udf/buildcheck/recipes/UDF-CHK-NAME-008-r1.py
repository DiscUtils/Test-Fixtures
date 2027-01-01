CASE = 'UDF-CHK-NAME-008'; ROUTE = 1
# Base: a HOST volume of its own. Variant 1 of 1..8 (the smallest).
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
CS = b'OSTA Compressed Unicode'
HOST = 'truncate -s 8M img.img; $MKUDFFS img.img'
EDITS = [
    {'structure': 'logicalVolDesc', 'field': 'descCharSet.charSetType', 'offset': 20, 'size': 1,
     'value': 1, 'at': 'both:lvd'},
]
# the record has every value 1 to 8 written: 2 to 8 in images v2 to v8
VALUES = (2, 3, 4, 5, 6, 7, 8)
HOST += ''.join('\ncp img.img v%d.img' % v for v in VALUES)
EDITS += [dict(e, value=v, image='v%d' % v) for v in VALUES for e in EDITS]
CHECKSUM = 'recompute'
CHECKS = [
    ('lvd', 20, 1, 1), ('lvd', 21, 23, CS), ('rvds:6', 20, 1, 1), ('fsd', 240, 1, 0),
    good('vds:6'), good('rvds:6'),
]
CHECKS += [('v%d!' % v + c[0], *c[1:3], v if c[:3] in (('lvd', 20, 1), ('rvds:6', 20, 1)) else c[3]) for v in VALUES for c in CHECKS]
