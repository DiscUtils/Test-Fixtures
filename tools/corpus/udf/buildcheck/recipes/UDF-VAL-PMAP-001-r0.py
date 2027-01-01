CASE = 'UDF-VAL-PMAP-001'; ROUTE = 0
# Base: UDF-BASE-015 recipe HOST. Edits repeated on the reserve copy.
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
HOST = '$MKUDFFS --media-type=hd --new-file img.img 8192'
EDITS = [
    {'structure': 'logicalVolDesc (main and reserve)', 'field': 'partitionNum (map 0)', 'offset': 444, 'size': 2,
     'value': 65535, 'at': 'both:lvd'},
    {'structure': 'partitionDesc (main and reserve)', 'field': 'partitionNumber', 'offset': 22, 'size': 2,
     'value': 65535, 'at': 'both:pd'},
]
CHECKSUM = 'recompute'
CHECKS = [
    ('pmap:0', 4, 2, 0xFFFF), ('rvds:6', 444, 2, 0xFFFF), ('pd', 22, 2, 0xFFFF), ('rvds:5', 22, 2, 0xFFFF),
    ('lvd', 256, 2, 0),
    good('vds:6'), good('rvds:6'), good('vds:5'), good('rvds:5'),
]
