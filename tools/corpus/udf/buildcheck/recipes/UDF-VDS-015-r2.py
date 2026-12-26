CASE = 'UDF-VDS-015'; ROUTE = 2
# 3072 blocks (the record choice): main VDS at block 96, a reserve VDS exists
# image b: the +2047 edge

def le(b): return int.from_bytes(b, 'little')
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def csum(b): return (sum(b[:4]) + sum(b[5:16])) & 0xFF
def good(b): return b[4] == csum(b) and le(b[8:10]) == crc(b[16:16 + le(b[10:12])])
def tags(loc):     # tag CRC and tag checksum of the located descriptor
    return [(loc, 8, 2, lambda i: crc(i.get(loc)[16:16 + le(i.get(loc)[10:12])])), (loc, 4, 1, lambda i: csum(i.get(loc)))]
def holds(f): return ('avdp', 0, 2, lambda i: 2 if f(i) else 0)     # a claim no locator reaches (2: it holds)
HOST = r'''
$MKUDFFS --new-file img.img 3072; cp img.img b.img
'''
EDITS = [
    {'structure': 'primaryVolDesc (main, position 0)', 'field': 'recordingDateAndTime.typeAndTimezone', 'offset': 376, 'size': 2, 'value': 6145, 'at': 'main:pvd'},
    {'structure': 'primaryVolDesc (main, position 0)', 'field': 'recordingDateAndTime.typeAndTimezone', 'offset': 376, 'size': 2, 'value': 6143, 'at': 'main:pvd', 'image': 'b'},
]
CHECKSUM = 'recompute'
CHECKS = [
    ('seq:0', 0, 2, 1),
    ('seq:0', 12, 4, 96),
    ('rseq:0', 0, 2, 1),
    ('seq:0', 376, 2, 0x1801),
    ('seq:0', 378, 2, ('ne', 0)),
    *tags('seq:0'),
    ('b!seq:0', 376, 2, 0x17FF),
    *tags('b!seq:0'),
]
