# variant A: 2048-byte blocks, 8192 blocks (chosen). Reserve copy left as built
CASE = 'UDF-SPARING-017'; ROUTE = 0
HOST = r'''
truncate -s 16M img.img; $MKUDFFS --blocksize=2048 --spartable=2 --packetlen=32 --udfrev=0x0201 img.img
'''
EDITS = [
    {'structure': 'sparablePartitionMap 0', 'field': 'packetLength', 'offset': 480, 'size': 2, 'value': 32768, 'at': 'main:lvd'},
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
    ('pmap:0', 40, 2, 0x8000),
    ('pmap:0', 44, 4, 312),
    ok(lambda i: num(i.get('pd'), 192) < 8192),
    *tags('lvd'),
    ('rvds:6', 480, 2, 32),
    ('st:0', 48, 2, 32),
]
