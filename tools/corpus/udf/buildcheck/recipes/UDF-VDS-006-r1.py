CASE = 'UDF-VDS-006'; ROUTE = 1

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
# base UDF-VDS-001 (recipes/UDF-VDS-001-r0.py)
HOST = r'''$MKUDFFS --new-file img.img 4096'''
EDITS = [
    {'structure': 'unallocSpaceDesc, main and reserve', 'field': 'numAllocDescs', 'offset': 20, 'size': 4, 'value': 1, 'at': 'both:usd'},
    {'structure': 'unallocSpaceDesc, main and reserve', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 16, 'at': 'both:usd'},
]
CHECKSUM = 'recompute'

CHECKS = [
    ('vds:7', 20, 4, 1),
    ('vds:7', 10, 2, 16),
    sealed('vds:7'),
    ('vds:7', 24, 4, 9728),
    ('vds:7', 28, 4, 77),
    ('vds:7', 32, 4, 8192),
    ('vds:7', 36, 4, 112),
    ('vds:7', 40, 4, 57344),
    ('vds:7', 44, 4, 144),
    ('vds:7', 48, 4, 3072),
    ('vds:7', 52, 4, 3833),
    ('vds:7', 56, 4, 49152),
    ('vds:7', 60, 4, 3840),
    ('vds:7', 64, 4, 73216),
    ('vds:7', 68, 4, 3952),
    ('rvds:7', 20, 4, 1),
    ('rvds:7', 10, 2, 16),
    sealed('rvds:7'),
    ('rvds:7', 24, 4, 9728),
    ('rvds:7', 28, 4, 77),
    ('rvds:7', 32, 4, 8192),
    ('rvds:7', 36, 4, 112),
    ('rvds:7', 40, 4, 57344),
    ('rvds:7', 44, 4, 144),
    ('rvds:7', 48, 4, 3072),
    ('rvds:7', 52, 4, 3833),
    ('rvds:7', 56, 4, 49152),
    ('rvds:7', 60, 4, 3840),
    ('rvds:7', 64, 4, 73216),
    ('rvds:7', 68, 4, 3952),
]
