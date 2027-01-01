CASE = 'UDF-VAL-VDS-018'; ROUTE = 0
# base: 2048-byte blocks, 4096 blocks; PVD copied to block 101, TD to 102
HOST = r'''
$MKUDFFS --blocksize=2048 --new-file img.img 4096
dd if=img.img of=img.img bs=2048 skip=101 seek=102 count=1 conv=notrunc 2>/dev/null
dd if=img.img of=img.img bs=2048 skip=96 seek=101 count=1 conv=notrunc 2>/dev/null
'''
EDITS = [
    {'structure': 'terminatingDesc', 'field': 'tagLocation', 'offset': 12, 'size': 4, 'value': 0x66, 'at': 'sector:102'},
    {'structure': 'primaryVolDesc', 'field': 'tagLocation', 'offset': 12, 'size': 4, 'value': 0x65, 'at': 'sector:101'},
    {'structure': 'primaryVolDesc', 'field': 'volDescSeqNum', 'offset': 16, 'size': 4, 'value': 0x1, 'at': 'sector:101'},
    {'structure': 'primaryVolDesc', 'field': 'volIdent', 'offset': 24, 'size': 32, 'value': b'\x08SECOND\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x07', 'at': 'sector:101'},
]
CHECKSUM = 'recompute'

def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def num(b):
    return int.from_bytes(b, 'little')
def sums(loc):
    # CRC over descCRCLength bytes and tag checksum, as the record's 'recompute' wants
    what = loc.rpartition('!')[2]     # the check's image is already that of loc
    return [(loc, 8, 2, lambda i: crc(i.get(what)[16:16 + num(i.get(what)[10:12])])),
            (loc, 4, 1, lambda i: (sum(i.get(what)[:4]) + sum(i.get(what)[5:16])) & 0xFF)]
CHECKS = [
    ('avdp', 20, 4, 96),
    ('seq:0', 0, 2, 1),
    ('seq:1', 0, 2, 6),
    ('seq:2', 0, 2, 5),
    ('seq:3', 0, 2, 7),
    ('seq:4', 0, 2, 4),
    ('seq:0', 16, 4, 1),
    ('seq:5', 0, 2, 1),
    ('seq:5', 12, 4, 101),
    ('seq:5', 16, 4, 1),
    ('seq:5', 24, 32, b'\x08SECOND\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x07'),
    ('seq:0', 24, 32, ('ne', 3166189940082864718613269121331309980362851143201109172953937539117128962824)),
    ('seq:5', 56, 1992, lambda i: i.get('seq:0')[56:2048]),
    ('seq:6', 0, 2, 8),
    ('seq:6', 12, 4, 102),
]
CHECKS += sums('seq:5')
CHECKS += sums('seq:6')
