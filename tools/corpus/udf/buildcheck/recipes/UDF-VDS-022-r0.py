CASE = 'UDF-VDS-022'; ROUTE = 0
# base: fresh image, 3072 blocks (record choice)
HOST = r'''
$MKUDFFS --new-file img.img 3072
'''
EDITS = [
    {'structure': 'impUseVolDesc', 'field': 'impIdent.ident', 'offset': 21, 'size': 23, 'value': b'*Other Info\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00', 'at': 'main:iuvd'},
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
    ('seq:4', 21, 23, b'*Other Info\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00'),
    ('seq:4', 20, 1, lambda i: i.get('rseq:4')[20]),
    ('seq:4', 44, 8, lambda i: i.get('rseq:4')[44:52]),
    ('rseq:4', 21, 12, b'*UDF LV Info'),
]
CHECKS += sums('seq:4')
