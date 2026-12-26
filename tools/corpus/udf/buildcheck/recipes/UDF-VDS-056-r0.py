CASE = 'UDF-VDS-056'; ROUTE = 0
# base: 2048-byte blocks, 4096 blocks; one value of each variant: flags 1, +NSR02, read-only
HOST = r'''
$MKUDFFS --blocksize=2048 --new-file img.img 4096
'''
EDITS = [
    {'structure': 'partitionDesc', 'field': 'partitionFlags', 'offset': 20, 'size': 2, 'value': 0x1, 'at': 'main:pd'},
    {'structure': 'partitionDesc', 'field': 'partitionContents.ident', 'offset': 25, 'size': 6, 'value': b'+NSR02', 'at': 'main:pd'},
    {'structure': 'partitionDesc', 'field': 'accessType', 'offset': 184, 'size': 4, 'value': 0x1, 'at': 'main:pd'},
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
    ('pd', 20, 2, 1),
    ('pd', 25, 23, b'+NSR02\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00'),
    ('pd', 184, 4, 1),
    ('rvds:5', 25, 6, b'+NSR03'),
    ('rvds:5', 184, 4, 4),
]
CHECKS += sums('pd')
