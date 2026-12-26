# packet-16 variant: 64 MiB (the record's choice). Main and reserve LVD
CASE = 'UDF-SPARING-031'; ROUTE = 1
HOST = r'''
truncate -s 64M img.img; $MKUDFFS --media-type=dvdrw --udfrev=0x0201 --sparspace=8192 --blocksize=2048 img.img
'''
EDITS = [
    {'structure': 'sparablePartitionMap 0', 'field': 'sizeSparingTable', 'offset': 484, 'size': 4, 'value': 16777216, 'at': 'main:lvd'},
    {'structure': 'sparablePartitionMap 0', 'field': 'sizeSparingTable', 'offset': 484, 'size': 4, 'value': 16777216, 'at': 'reserve:lvd'},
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
    ('pmap:0', 5, 23, b'*UDF Sparable Partition'),
    ('pmap:0', 40, 2, 16), ('pmap:0', 42, 1, 2), ('pmap:0', 44, 4, 16777216),
    ('lvd', 212, 4, 2048),
    *tags('lvd'),
    ('rvds:6', 484, 4, 16777216),
    *tags('rvds:6'),
    # both tables: 512 entries, all unused (the st locator would read sizeSparingTable bytes)
    ok(lambda i: all(num(i.block(num(i.pmap(0), 48 + 4 * t)), 48, 2) == 512 for t in (0, 1))),
    ok(lambda i: all(i.block(num(i.pmap(0), 48 + 4 * t), 3)[56 + 8 * n:60 + 8 * n] == b'\xff' * 4
                     for t in (0, 1) for n in range(512))),
]
