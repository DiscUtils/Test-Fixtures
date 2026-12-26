CASE = 'UDF-SPACE-016'; ROUTE = 0
# Base: UDF-SPACE-002 recipe HOST. F1..F3 = 16 blocks each at partition blocks 100, 200 and 300 (512-byte blocks; inside the base's free extent).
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
HOST = 'truncate -s 8M img.img; $MKUDFFS --media-type=hd --space=unalloctable img.img'
EDITS = [
    {'structure': 'unallocSpaceEntry of partition 0', 'field': 'icbTag.flags', 'offset': 34, 'size': 2,
     'value': 0, 'at': 'space:unalloc_table'},
    {'structure': 'unallocSpaceEntry of partition 0', 'field': 'lengthAllocDescs', 'offset': 36, 'size': 4,
     'value': 24, 'at': 'space:unalloc_table'},
    {'structure': 'unallocSpaceEntry of partition 0', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2,
     'value': 48, 'at': 'space:unalloc_table'},
    {'structure': 'unallocSpaceEntry of partition 0', 'field': 'allocDescs[0..2]', 'offset': 40, 'size': 24,
     'value': b'\x00 \x00@d\x00\x00\x00\x00 \x00@\xc8\x00\x00\x00\x00 \x00@,\x01\x00\x00', 'at': 'space:unalloc_table'},
    {'structure': 'logicalVolIntegrityDesc', 'field': 'freeSpaceTable[0]', 'offset': 80, 'size': 4,
     'value': 48, 'at': 'lvid'},
]
CHECKSUM = 'recompute'
CHECKS = [
    ('lvd', 212, 4, 512), good('lvid'), ('lvid', 80, 4, 48),
    ok(lambda i: le(use(i), 0, 2) == 263 and sealed(use(i))),
    ok(lambda i: le(use(i), 34, 2) == 0 and le(use(i), 36) == 24 and le(use(i), 10, 2) == 48),
    ok(lambda i: [(le(use(i), 40 + 8 * k), le(use(i), 44 + 8 * k)) for k in range(3)] == [(0x40002000, 100), (0x40002000, 200), (0x40002000, 300)]),
    ok(lambda i: le(i.get('pd'), 192) >= 416),
]
