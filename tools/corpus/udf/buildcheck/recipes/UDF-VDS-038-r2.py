CASE = 'UDF-VDS-038'; ROUTE = 2
# base: fresh image, 1024 blocks; main LVD only
HOST = r'''
$MKUDFFS --new-file img.img 1024
'''
EDITS = [
    {'structure': 'logicalVolDesc', 'field': 'impIdent.ident', 'offset': 273, 'size': 23, 'value': b'*Corpus Test Impl\x00\x00\x00\x00\x00\x00', 'at': 'main:lvd'},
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
    ('seq:1', 0, 2, 6),
    ('lvd', 273, 23, b'*Corpus Test Impl\x00\x00\x00\x00\x00\x00'),
    ('rvds:6', 273, 23, ('ne', 36899936606534086961169004892735287542570)),
    ('lvd', 304, 128, lambda i: i.get('rvds:6')[304:432]),
]
CHECKS += sums('lvd')
