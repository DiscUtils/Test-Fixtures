CASE = 'UDF-ICB-022'; ROUTE = 1
HOST = r'''
truncate -s 4M img.img; $MKUDFFS img.img
'''
EDITS = [
    {'structure': 'fileEntry icbTag', 'field': 'priorRecordedNumDirectEntries', 'offset': 16, 'size': 4, 'value': 3, 'at': 'path:/'},
    {'structure': 'fileEntry icbTag', 'field': 'numEntries', 'offset': 24, 'size': 2, 'value': 5, 'at': 'path:/'},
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
    ('fe:/', 16, 4, 3), ('fe:/', 20, 2, 4), ('fe:/', 24, 2, 5),
    *tags('fe:/'),
]
