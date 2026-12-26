CASE = 'UDF-SPACE-034'; ROUTE = 1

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
# reserve copy too (the record's labelled choice); 4 MiB is a choice
HOST = r'''truncate -s 4M img.img; $MKUDFFS --media-type=hd --space=unallocbitmap img.img'''
EDITS = [
    {'structure': 'partitionDesc, main and reserve', 'field': 'accessType', 'offset': 184, 'size': 4, 'value': 2, 'at': 'both:pd'},
]
CHECKSUM = 'recompute'

CHECKS = [
    ('pd', 184, 4, 2),
    ('rvds:5', 184, 4, 2),
    sealed('pd'),
    sealed('rvds:5'),
    ('pd', 56, 8, 0),
    ('pd', 64, 4, ('ne', 0)),
    ('pd', 80, 8, 0),
    ('pd', 88, 8, 0),
    ('sbd', 0, 2, 264),
    ('lvd', 268, 4, 1),
    ('pmap:0', 0, 1, 1),
]
