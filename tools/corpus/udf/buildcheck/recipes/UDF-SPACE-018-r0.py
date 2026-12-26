CASE = 'UDF-SPACE-018'; ROUTE = 0
# base UDF-SPACE-002 (the HOST of its recipe)
def le(b, o=0, n=4):
    return int.from_bytes(b[o:o + n], 'little')
def crc16(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def good(b):
    """tag checksum and descriptor CRC of the descriptor at b[0] are right"""
    n = le(b, 10, 2)
    return (sum(b[:4]) + sum(b[5:16])) & 0xFF == b[4] and 16 + n <= len(b) and crc16(b[16:16 + n]) == le(b, 8, 2)
# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def ok(cond, img=''):
    return (img + 'avdp', 0, 2, lambda i: 2 if cond(i) else 0)
def sealed(loc, at=0, img=''):
    return ok(lambda i: good(i.get(loc)[at:]), img)
HOST = r'''
truncate -s 8M img.img; $MKUDFFS --media-type=hd --space=unalloctable img.img
'''
EDITS = [
    {'structure': 'unallocSpaceEntry of partition 0', 'field': 'lengthAllocDescs', 'offset': 36, 'size': 4, 'value': 0, 'at': 'space:unalloc_table'},
    {'structure': 'unallocSpaceEntry of partition 0', 'field': 'tag.descCRCLength', 'offset': 10, 'size': 2, 'value': 24, 'at': 'space:unalloc_table'},
    {'structure': 'unallocSpaceEntry of partition 0', 'field': 'allocDescs[0]', 'offset': 40, 'size': 8, 'value': b'\x00\x00\x00\x00\x00\x00\x00\x00', 'at': 'space:unalloc_table'},
    {'structure': 'logicalVolIntegrityDesc', 'field': 'freeSpaceTable[0]', 'offset': 80, 'size': 4, 'value': 0, 'at': 'lvid'},
]
CHECKSUM = 'recompute'
def use(i):
    return i.block(le(i.get('pd'), 188) + le(i.get('pd'), 60))
CHECKS = [ok(lambda i: le(use(i), 0, 2) == 263 and good(use(i))),
          ok(lambda i: le(use(i), 36) == 0 and le(use(i), 10, 2) == 24 and use(i)[40:48] == bytes(8)),
          ('lvid', 80, 4, 0), sealed('lvid')]
