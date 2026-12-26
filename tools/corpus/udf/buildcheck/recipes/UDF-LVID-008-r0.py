CASE = 'UDF-LVID-008'; ROUTE = 0

def le(b, o=0, n=4):
    return int.from_bytes(b[o:o + n], 'little')
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def csum(b):
    return (sum(b[:4]) + sum(b[5:16])) & 0xFF
def good(b):
    n = le(b, 10, 2)
    return csum(b) == b[4] and 16 + n <= len(b) and crc(b[16:16 + n]) == le(b, 8, 2)
# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def holds(f):
    return ('avdp', 0, 2, lambda i: 2 if f(i) else 0)
def sealed(loc, at=0):      # tag checksum and descriptor CRC
    return holds(lambda i: good(i.get(loc)[at:]))
# base UDF-LVID-007 (recipes/UDF-LVID-007-r0.py); 46 + 16 = 62, descCRCLength 118 + 16 = 134 (checked)
HOST = r'''truncate -s 8M img.img; $MKUDFFS img.img'''
EDITS = [
    {'structure': 'logicalVolIntegrityDesc', 'field': 'lengthOfImpUse', 'offset': 76, 'size': 4, 'value': 62, 'at': 'lvid'},
    {'structure': 'logicalVolIntegrityDesc', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 134, 'at': 'lvid'},
    {'structure': 'logicalVolIntegrityDesc', 'field': 'impUse extra bytes', 'offset': 134, 'size': 16, 'value': b'\xa5' * 16, 'at': 'lvid'},
]
CHECKSUM = 'recompute'

CHECKS = [
    ('lvid', 72, 4, 1),
    ('lvid', 76, 4, 62),
    ('lvid', 10, 2, 134),
    ('lvid', 89, 12, b'*Linux UDFFS'),
    ('lvid', 128, 2, 513),
    ('lvid', 134, 16, b'\xa5' * 16),
    sealed('lvid'),
]
