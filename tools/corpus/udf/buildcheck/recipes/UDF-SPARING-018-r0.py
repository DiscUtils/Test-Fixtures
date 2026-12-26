# 8 MiB (chosen). img: flags 01, b: 02, c: 03. Reserve copy left as built
CASE = 'UDF-SPARING-018'; ROUTE = 0
HOST = r'''
truncate -s 8M img.img; $MKUDFFS --spartable=2 --packetlen=32 --udfrev=0x0201 img.img; cp img.img b.img; cp img.img c.img
'''
EDITS = [
    {'structure': 'sparablePartitionMap 0', 'field': 'partIdent.flags', 'offset': 444, 'size': 1, 'value': 1, 'at': 'main:lvd'},
    {'structure': 'sparablePartitionMap 0', 'field': 'partIdent.flags', 'offset': 444, 'size': 1, 'value': 2, 'at': 'main:lvd', 'image': 'b'},
    {'structure': 'sparablePartitionMap 0', 'field': 'partIdent.flags', 'offset': 444, 'size': 1, 'value': 3, 'at': 'main:lvd', 'image': 'c'},
]
CHECKSUM = 'recompute'

def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def num(b, o, s=4):
    return int.from_bytes(b[o:o + s], 'little')
def tags(loc, at=0):
    # tag CRC and tag checksum of the descriptor at byte `at` of the located structure
    return [(loc, at + 8, 2, lambda i: crc(i.get(loc)[at + 16:at + 16 + num(i.get(loc), at + 10, 2)])),
            (loc, at + 4, 1, lambda i: (sum(i.get(loc)[at:at + 4]) + sum(i.get(loc)[at + 5:at + 16])) & 0xFF)]
# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def ok(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0)
CHECKS = [
    ('pmap:0', 4, 1, 1), ('pmap:0', 5, 23, b'*UDF Sparable Partition'),
    *tags('lvd'),
    ('b!pmap:0', 4, 1, 2), ('b!pmap:0', 5, 23, b'*UDF Sparable Partition'),
    *tags('b!lvd'),
    ('c!pmap:0', 4, 1, 3), ('c!pmap:0', 5, 23, b'*UDF Sparable Partition'),
    *tags('c!lvd'),
    ('rvds:6', 444, 1, 0),
]
