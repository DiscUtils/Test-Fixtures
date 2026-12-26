CASE = 'UDF-FSD-012'; ROUTE = 0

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
HOST = r'''truncate -s 4M img.img; $MKUDFFS img.img'''
EDITS = [
    {'structure': 'fileSetDesc', 'field': 'domainIdent.ident', 'offset': 417, 'size': 23, 'value': b'*ECMA-167 Volume'.ljust(23, b'\0'), 'at': 'fsd'},
]
CHECKSUM = 'recompute'

CHECKS = [
    ('fsd', 417, 23, b'*ECMA-167 Volume'.ljust(23, b'\0')),
    sealed('fsd'),
    ('fsd', 416, 1, 0),
    ('lvd', 217, 19, b'*OSTA UDF Compliant'),
]
