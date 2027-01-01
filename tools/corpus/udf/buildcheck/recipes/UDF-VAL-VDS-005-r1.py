CASE = 'UDF-VAL-VDS-005'; ROUTE = 1
# base UDF-VAL-VDS-001; block copies by dd in HOST
HOST = r'''
$MKUDFFS --new-file img.img 4096
dd if=img.img of=b96 bs=512 skip=96 count=1 status=none
dd if=img.img of=b101 bs=512 skip=101 count=1 status=none
dd if=b101 of=img.img bs=512 seek=102 conv=notrunc status=none
dd if=b96 of=img.img bs=512 seek=101 conv=notrunc status=none
'''
EDITS = [
    {'structure': 'primaryVolDesc copy at position 5', 'field': 'descTag.tagLocation', 'offset': 12, 'size': 4, 'value': 101, 'at': 'sector:101'},
    {'structure': 'terminatingDesc', 'field': 'descTag.tagLocation', 'offset': 12, 'size': 4, 'value': 102, 'at': 'sector:102'},
    {'structure': 'primaryVolDesc at position 0', 'field': 'volDescSeqNum', 'offset': 16, 'size': 4, 'value': 100, 'at': 'sector:96'},
    {'structure': 'primaryVolDesc copy at position 5', 'field': 'volDescSeqNum', 'offset': 16, 'size': 4, 'value': 0, 'at': 'sector:101'},
    {'structure': 'primaryVolDesc copy at position 5', 'field': 'volIdent', 'offset': 25, 'size': 1, 'value': 90, 'at': 'sector:101'},
]
CHECKSUM = 'recompute'

def u(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def cks(b):
    return (sum(b[:4]) + sum(b[5:16])) & 0xFF
def sealed(loc):
    """tag checksum and CRC of the descriptor hold"""
    return [(loc, 4, 1, lambda i: cks(i.get(loc))), (loc, 8, 2, lambda i: crc(i.get(loc)[16:16 + u(i.get(loc), 10, 2)]))]
def holds(cond):
    # reads the tag identifier of the file set descriptor (256) and expects it only when the condition holds
    return ('fsd', 0, 2, lambda i: 256 if cond(i) else 0)
def whole(b):
    return b[4] == cks(b) and u(b, 8, 2) == crc(b[16:16 + u(b, 10, 2)])
CHECKS = [
    ('seq:0', 0, 2, 1),
    ('seq:0', 12, 4, 96),
    *sealed('seq:0'),
    ('seq:1', 0, 2, 6),
    ('seq:1', 12, 4, 97),
    *sealed('seq:1'),
    ('seq:2', 0, 2, 5),
    ('seq:2', 12, 4, 98),
    *sealed('seq:2'),
    ('seq:3', 0, 2, 7),
    ('seq:3', 12, 4, 99),
    *sealed('seq:3'),
    ('seq:4', 0, 2, 4),
    ('seq:4', 12, 4, 100),
    *sealed('seq:4'),
    ('seq:5', 0, 2, 1),
    ('seq:5', 12, 4, 101),
    *sealed('seq:5'),
    ('seq:6', 0, 2, 8),
    ('seq:6', 12, 4, 102),
    *sealed('seq:6'),
    ('seq:0', 16, 4, 100),
    ('seq:5', 16, 4, 0),
    ('seq:5', 25, 1, 0x5A),
    ('seq:0', 25, 1, ('ne', 0x5A)),
    ('rseq:0', 0, 2, 1),
    ('rseq:1', 0, 2, 6),
    ('rseq:2', 0, 2, 5),
    ('rseq:3', 0, 2, 7),
    ('rseq:4', 0, 2, 4),
    ('rseq:5', 0, 2, 8),
]
