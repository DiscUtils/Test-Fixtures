CASE = 'UDF-VAL-VDS-007'; ROUTE = 0
HOST = r'''
$MKUDFFS --new-file img.img 4096
# the record's how: TD 101 -> 102, then block 97 -> 101 (512-byte blocks)
dd if=img.img of=img.img bs=512 skip=101 seek=102 count=1 conv=notrunc status=none
dd if=img.img of=img.img bs=512 skip=97 seek=101 count=1 conv=notrunc status=none
'''
EDITS = [
    {'structure': 'logicalVolDesc at position 5', 'field': 'descTag.tagLocation', 'offset': 12, 'size': 4, 'value': 101, 'at': 'sector:101'},
    {'structure': 'logicalVolDesc at position 5', 'field': 'volDescSeqNum', 'offset': 16, 'size': 4, 'value': 100, 'at': 'sector:101'},
    {'structure': 'logicalVolDesc at position 5', 'field': 'logicalVolIdent', 'offset': 85, 'size': 1, 'value': b'Z', 'at': 'sector:101'},
    {'structure': 'terminatingDesc at position 6 of the main volume descriptor sequence', 'field': 'descTag.tagLocation', 'offset': 12, 'size': 4, 'value': 102, 'at': 'sector:102'},
]
CHECKSUM = 'recompute'

def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def le(b, o, n):
    return int.from_bytes(b[o:o + n], 'little')
def cksum(b):
    return (sum(b[:4]) + sum(b[5:16])) & 0xFF
def tag_good(b):
    return cksum(b) == b[4] and le(b, 8, 2) == crc(b[16:16 + le(b, 10, 2)])
def tags(loc):      # tag checksum and descriptor CRC
    return [(loc, 4, 1, lambda i: cksum(i.get(loc))),
            (loc, 8, 2, lambda i: crc(i.get(loc)[16:16 + le(i.get(loc), 10, 2)]))]
CHECKS = [
    ('seq:5', 12, 4, 101), ('seq:5', 16, 4, 100),
    ('seq:6', 0, 2, 8), ('seq:6', 12, 4, 102),
    ('seq:5', 0, 2, 6), ('seq:5', 84, 1, 8), ('seq:5', 85, 1, b'Z'),
    ('seq:1', 0, 2, 6), ('seq:1', 85, 1, ('ne', 0x5A)),
    ('seq:1', 16, 4, lambda i: le(i.get('seq:1'), 16, 4) if le(i.get('seq:1'), 16, 4) < 100 else 0xFFFFFFFF),
] + tags('seq:5') + tags('seq:6')
