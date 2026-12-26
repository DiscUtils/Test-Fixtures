CASE = 'UDF-VDS-038'; ROUTE = 1
# base: fresh image, 1024 blocks; main LVD only
HOST = r'''
$MKUDFFS --new-file img.img 1024
'''
EDITS = [
    {'structure': 'logicalVolDesc', 'field': 'impUse', 'offset': 304, 'size': 128, 'value': b'\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5\xa5', 'at': 'main:lvd'},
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
    ('lvd', 304, 128, b'\xa5' * 128),
    ('rvds:6', 304, 128, ('ne', num(b'\xa5' * 128))),
    ('lvd', 432, 4, 8192),
    ('lvd', 440, 2, 0x0601),
]
CHECKS += sums('lvd')
