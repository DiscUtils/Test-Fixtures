CASE = 'UDF-VAL-PMAP-002'; ROUTE = 0
# Base: UDF-BASE-015 recipe HOST. Edits repeated on the reserve copy.
# NOT CHECKED the Linux log line.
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
    {'structure': 'logicalVolDesc (main and reserve)', 'field': 'mapTableLength', 'offset': 264, 'size': 4,
     'value': 70, 'at': 'both:lvd'},
    {'structure': 'logicalVolDesc (main and reserve)', 'field': 'numPartitionMaps', 'offset': 268, 'size': 4,
     'value': 2, 'at': 'both:lvd'},
    {'structure': 'logicalVolDesc (main and reserve)', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2,
     'value': 494, 'at': 'both:lvd'},
    {'structure': 'logicalVolDesc (main and reserve)', 'field': 'partitionMapType, partitionMapLength', 'offset': 446, 'size': 2,
     'value': b'\x02@', 'at': 'both:lvd'},
    {'structure': 'logicalVolDesc (main and reserve)', 'field': 'reserved', 'offset': 448, 'size': 2,
     'value': b'\x00\x00', 'at': 'both:lvd'},
    {'structure': 'logicalVolDesc (main and reserve)', 'field': 'partIdent.flags', 'offset': 450, 'size': 1,
     'value': 0, 'at': 'both:lvd'},
    {'structure': 'logicalVolDesc (main and reserve)', 'field': 'partIdent.ident', 'offset': 451, 'size': 23,
     'value': b'*UDF Unknown Part\x00\x00\x00\x00\x00\x00', 'at': 'both:lvd'},
]
CHECKSUM = 'recompute'
CHECKS = [
    ('lvd', 264, 4, 70), ('lvd', 268, 4, 2), ('lvd', 10, 2, 494),
    ('lvd', 440, 6, bytes([1, 6, 1, 0, 0, 0])),
    ('pmap:1', 0, 4, bytes([2, 64, 0, 0])), ('pmap:1', 4, 1, 0), ('pmap:1', 5, 23, b'*UDF Unknown Part' + bytes(6)),
    ('pmap:1', 28, 36, bytes(36)),
    ('rvds:6', 264, 4, 70), ('rvds:6', 446, 2, b'\x02\x40'), ('rvds:6', 451, 23, b'*UDF Unknown Part' + bytes(6)),
    good('vds:6'), good('rvds:6'),
]
