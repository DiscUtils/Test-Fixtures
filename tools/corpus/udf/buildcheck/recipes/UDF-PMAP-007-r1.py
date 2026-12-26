# sparable 2.01 base of route 0, 32768 blocks (chosen). img: suffix 0x0250, b: 0x0260
CASE = 'UDF-PMAP-007'; ROUTE = 1
HOST = r'''
$MKUDFFS --media-type=hd --spartable=2 --packetlen=32 --udfrev=0x0201 --new-file img.img 32768; cp img.img b.img
'''
EDITS = [
    {'structure': 'sparablePartitionMap 0', 'field': 'partIdent.identSuffix[0..1]', 'offset': 468, 'size': 2, 'value': 592, 'at': 'main:lvd'},
    {'structure': 'sparablePartitionMap 0', 'field': 'partIdent.identSuffix[0..1]', 'offset': 468, 'size': 2, 'value': 592, 'at': 'reserve:lvd'},
    {'structure': 'sparablePartitionMap 0', 'field': 'partIdent.identSuffix[0..1]', 'offset': 468, 'size': 2, 'value': 608, 'at': 'main:lvd', 'image': 'b'},
    {'structure': 'sparablePartitionMap 0', 'field': 'partIdent.identSuffix[0..1]', 'offset': 468, 'size': 2, 'value': 608, 'at': 'reserve:lvd', 'image': 'b'},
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
    ('pmap:0', 5, 23, b'*UDF Sparable Partition'), ('pmap:0', 28, 2, 592), ('pmap:0', 40, 2, 32),
    *tags('lvd'),
    ('rvds:6', 468, 2, 592),
    *tags('rvds:6'),
    ('b!pmap:0', 5, 23, b'*UDF Sparable Partition'), ('b!pmap:0', 28, 2, 608), ('b!pmap:0', 40, 2, 32),
    *tags('b!lvd'),
    ('b!rvds:6', 468, 2, 608),
    *tags('b!rvds:6'),
]
