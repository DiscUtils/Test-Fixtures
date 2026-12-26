CASE = 'UDF-VDS-023'; ROUTE = 0
# base: fresh image, 3072 blocks; the reserve PD keeps the +NSR03 half
HOST = r'''
$MKUDFFS --new-file img.img 3072
'''
EDITS = [
    {'structure': 'partitionDesc', 'field': 'partitionContents.ident', 'offset': 25, 'size': 23, 'value': b'+NSR02\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00', 'at': 'main:pd'},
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
    ('seq:2', 0, 2, 5),
    ('seq:4', 0, 2, 4),
    ('seq:5', 0, 2, 8),
    ('pd', 25, 23, b'+NSR02\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00'),
    ('rvds:5', 25, 23, b'+NSR03\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00'),
]
CHECKS += sums('pd')
