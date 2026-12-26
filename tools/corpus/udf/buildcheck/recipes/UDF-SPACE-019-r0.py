CASE = 'UDF-SPACE-019'; ROUTE = 0
# Base: UDF-SPACE-016 build[0] (its edits first, on UDF-SPACE-002's HOST). B = 400.
# F1..F3 = 16 blocks each at partition blocks 100, 200 and 300 (512-byte blocks; inside the base's free extent).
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
    {'structure': 'unallocSpaceEntry of partition 0', 'field': 'lengthAllocDescs', 'offset': 36, 'size': 4,
     'value': 16, 'at': 'space:unalloc_table'},
    {'structure': 'unallocSpaceEntry of partition 0', 'field': 'tag.descCRCLength', 'offset': 10, 'size': 2,
     'value': 40, 'at': 'space:unalloc_table'},
    {'structure': 'unallocSpaceEntry of partition 0', 'field': 'allocDescs[1]', 'offset': 48, 'size': 8,
     'value': b'\x00\x02\x00\xc0\x90\x01\x00\x00', 'at': 'space:unalloc_table'},
    {'structure': 'allocExtDesc at partition block 400', 'field': 'tagIdent', 'offset': 0, 'size': 2,
     'value': 258, 'at': 'lb:0:400'},
    {'structure': 'allocExtDesc at partition block 400', 'field': 'descVersion', 'offset': 2, 'size': 2,
     'value': 3, 'at': 'lb:0:400'},
    {'structure': 'allocExtDesc at partition block 400', 'field': 'descCRCLength', 'offset': 10, 'size': 2,
     'value': 24, 'at': 'lb:0:400'},
    {'structure': 'allocExtDesc at partition block 400', 'field': 'tagLocation', 'offset': 12, 'size': 4,
     'value': 400, 'at': 'lb:0:400'},
    {'structure': 'allocExtDesc at partition block 400', 'field': 'previousAllocExtLocation', 'offset': 16, 'size': 4,
     'value': 0, 'at': 'lb:0:400'},
    {'structure': 'allocExtDesc at partition block 400', 'field': 'lengthAllocDescs', 'offset': 20, 'size': 4,
     'value': 16, 'at': 'lb:0:400'},
    {'structure': 'allocExtDesc at partition block 400', 'field': 'allocDescs F2, F3', 'offset': 24, 'size': 16,
     'value': b'\x00 \x00@\xc8\x00\x00\x00\x00 \x00@,\x01\x00\x00', 'at': 'lb:0:400'},
]
CHECKSUM = 'recompute'
CHECKS = [
    ok(lambda i: le(use(i), 0, 2) == 263 and sealed(use(i))),
    ok(lambda i: le(use(i), 36) == 16 and le(use(i), 10, 2) == 40),
    ok(lambda i: (le(use(i), 40), le(use(i), 44)) == (0x40002000, 100)),
    ok(lambda i: (le(use(i), 48), le(use(i), 52)) == (0xC0000200, 400)),
    ok(lambda i: le(pb(i, 400), 0, 2) == 258 and le(pb(i, 400), 12) == 400 and sealed(pb(i, 400))),
    ok(lambda i: (le(pb(i, 400), 2, 2), le(pb(i, 400), 10, 2), le(pb(i, 400), 16), le(pb(i, 400), 20)) == (3, 24, 0, 16)),
    ok(lambda i: [(le(pb(i, 400), 24 + 8 * k), le(pb(i, 400), 28 + 8 * k)) for k in range(2)] == [(0x40002000, 200), (0x40002000, 300)]),
    ('lvid', 80, 4, 48),
]
