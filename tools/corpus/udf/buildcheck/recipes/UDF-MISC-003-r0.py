# 8 MiB is a choice; NOT CHECKED that cdrwtool itself lays the volume out the same
CASE = 'UDF-MISC-003'; ROUTE = 0
HOST = r'''
truncate -s 8M img.img; $MKUDFFS --media-type=cdrw --udfrev=0x0150 --blocksize=2048 img.img
'''
EDITS = [
    {'structure': 'primaryVolDesc', 'field': 'appIdent.ident', 'offset': 345, 'size': 23, 'value': b'*Linux cdrwtool 2.3' + bytes(4), 'at': 'main:pvd'},
    {'structure': 'primaryVolDesc', 'field': 'appIdent.ident', 'offset': 345, 'size': 23, 'value': b'*Linux cdrwtool 2.3' + bytes(4), 'at': 'reserve:pvd'},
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
    ('pvd', 345, 23, b'*Linux cdrwtool 2.3' + bytes(4)), ('rvds:1', 345, 23, b'*Linux cdrwtool 2.3' + bytes(4)),
    ('pmap:0', 0, 1, 2), ('pmap:0', 5, 23, b'*UDF Sparable Partition'), ('pmap:0', 40, 2, 32), ('pmap:0', 42, 1, 2),
    ('pd', 184, 4, 3), ('pd', 56, 4, 0), ('pd', 64, 4, ('ne', 0)), ('lvd', 240, 2, 0x0150),
    *tags('pvd'), *tags('rvds:1'),
]
