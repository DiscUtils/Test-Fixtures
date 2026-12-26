# 2048-byte blocks, 4 MiB (chosen). Main and reserve LVD, and the FSD
CASE = 'UDF-PMAP-037'; ROUTE = 0
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --media-type=hd --blocksize=2048 img.img
'''
EDITS = [
    {'structure': 'logicalVolDesc', 'field': 'mapTableLength', 'offset': 264, 'size': 4, 'value': 76, 'at': 'main:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'numPartitionMaps', 'offset': 268, 'size': 4, 'value': 3, 'at': 'main:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'descCRCLength', 'offset': 10, 'size': 2, 'value': 500, 'at': 'main:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'map 1 type, length', 'offset': 446, 'size': 2, 'value': b'\x02@', 'at': 'main:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'map 1 reserved', 'offset': 448, 'size': 2, 'value': b'\x00\x00', 'at': 'main:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'map 1 partIdent.flags', 'offset': 450, 'size': 1, 'value': b'\x00', 'at': 'main:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'map 1 partIdent.ident', 'offset': 451, 'size': 23, 'value': b'*UDF Unknown Part\x00\x00\x00\x00\x00\x00', 'at': 'main:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'map 2 type 1', 'offset': 510, 'size': 6, 'value': b'\x01\x06\x01\x00\x00\x00', 'at': 'main:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'mapTableLength', 'offset': 264, 'size': 4, 'value': 76, 'at': 'reserve:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'numPartitionMaps', 'offset': 268, 'size': 4, 'value': 3, 'at': 'reserve:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'descCRCLength', 'offset': 10, 'size': 2, 'value': 500, 'at': 'reserve:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'map 1 type, length', 'offset': 446, 'size': 2, 'value': b'\x02@', 'at': 'reserve:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'map 1 reserved', 'offset': 448, 'size': 2, 'value': b'\x00\x00', 'at': 'reserve:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'map 1 partIdent.flags', 'offset': 450, 'size': 1, 'value': b'\x00', 'at': 'reserve:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'map 1 partIdent.ident', 'offset': 451, 'size': 23, 'value': b'*UDF Unknown Part\x00\x00\x00\x00\x00\x00', 'at': 'reserve:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'map 2 type 1', 'offset': 510, 'size': 6, 'value': b'\x01\x06\x01\x00\x00\x00', 'at': 'reserve:lvd'},
    {'structure': 'fileSetDesc', 'field': 'rootDirectoryICB.extLocation.partitionReferenceNum', 'offset': 408, 'size': 2, 'value': 1, 'at': 'fsd'},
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
    ('lvd', 264, 4, 76), ('lvd', 268, 4, 3), ('lvd', 10, 2, 500), ('lvd', 212, 4, 2048),
    ('lvd', 440, 6, bytes([1, 6, 1, 0, 0, 0])), ('lvd', 446, 5, bytes([2, 64, 0, 0, 0])), ('lvd', 451, 23, b'*UDF Unknown Part\x00\x00\x00\x00\x00\x00'),
    ('lvd', 474, 36, bytes(36)), ('lvd', 510, 6, bytes([1, 6, 1, 0, 0, 0])), ('lvd', 256, 2, 0),
    *tags('lvd'),
    ('rvds:6', 264, 4, 76), ('rvds:6', 268, 4, 3), ('rvds:6', 10, 2, 500), ('rvds:6', 212, 4, 2048),
    ('rvds:6', 440, 6, bytes([1, 6, 1, 0, 0, 0])), ('rvds:6', 446, 5, bytes([2, 64, 0, 0, 0])), ('rvds:6', 451, 23, b'*UDF Unknown Part\x00\x00\x00\x00\x00\x00'),
    ('rvds:6', 474, 36, bytes(36)), ('rvds:6', 510, 6, bytes([1, 6, 1, 0, 0, 0])), ('rvds:6', 256, 2, 0),
    *tags('rvds:6'),
    ('fsd', 408, 2, 1),
    *tags('fsd'),
]
