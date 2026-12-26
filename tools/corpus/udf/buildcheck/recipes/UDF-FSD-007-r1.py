CASE = 'UDF-FSD-007'; ROUTE = 1
HOST = r'''
truncate -s 4M img.img; $MKUDFFS img.img
'''
EDITS = [
    {'structure': 'fileSetDesc', 'field': 'charSetList', 'offset': 32, 'size': 4, 'value': 3, 'at': 'fsd'},
    {'structure': 'fileSetDesc', 'field': 'maxCharSetList', 'offset': 36, 'size': 4, 'value': 3, 'at': 'fsd'},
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
    ('fsd', 32, 4, 3), ('fsd', 36, 4, 3),
    ('fsd', 0, 2, 256), *tags('fsd'),
]
