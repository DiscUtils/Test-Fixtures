# the empty form; the filled form is the writer route (r0)
CASE = 'UDF-FSD-009'; ROUTE = 1
HOST = r'''
truncate -s 4M img.img; $MKUDFFS img.img
'''
EDITS = [
    {'structure': 'fileSetDesc', 'field': 'logicalVolIdent', 'offset': 112, 'size': 128, 'value': bytes(128), 'at': 'fsd'},
    {'structure': 'fileSetDesc', 'field': 'fileSetIdent', 'offset': 304, 'size': 32, 'value': bytes(32), 'at': 'fsd'},
    {'structure': 'fileSetDesc', 'field': 'copyrightFileIdent', 'offset': 336, 'size': 32, 'value': bytes(32), 'at': 'fsd'},
    {'structure': 'fileSetDesc', 'field': 'abstractFileIdent', 'offset': 368, 'size': 32, 'value': bytes(32), 'at': 'fsd'},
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
    k = loc.split('!')[-1]
    return [(loc, at + 8, 2, lambda i: crc(i.get(k)[at + 16:at + 16 + num(i.get(k), at + 10, 2)])),
            (loc, at + 4, 1, lambda i: (sum(i.get(k)[at:at + 4]) + sum(i.get(k)[at + 5:at + 16])) & 0xFF)]
def ok(cond):
    # a claim no locator reaches: expected 2 (the anchor's tag identifier) when true, 0 when false
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0)
CHECKS = [
    ('fsd', 48, 1, 0), ('fsd', 49, 23, b'OSTA Compressed Unicode'),
    ('fsd', 112, 128, bytes(128)), ('fsd', 304, 32, bytes(32)), ('fsd', 336, 32, bytes(32)), ('fsd', 368, 32, bytes(32)),
    ('fsd', 0, 2, 256), *tags('fsd'),
]
