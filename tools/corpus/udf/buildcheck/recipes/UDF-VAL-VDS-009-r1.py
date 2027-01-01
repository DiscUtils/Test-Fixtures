CASE = 'UDF-VAL-VDS-009'; ROUTE = 1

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
# OPEN: the record names no characters; smallest choice two CJK characters (used length 5)
HOST = r'''truncate -s 1536K img.img; $MKUDFFS --new-file img.img 3072'''
EDITS = [
    {'structure': 'primaryVolDesc, main', 'field': 'volIdent', 'offset': 24, 'size': 32, 'value': (b'\x10' + '\u65e5\u672c'.encode('utf-16-be')).ljust(31, b'\0') + bytes([5]), 'at': 'main:pvd'},
]
CHECKSUM = 'recompute'

CHECKS = [
    ('pvd', 24, 32, (b'\x10' + '\u65e5\u672c'.encode('utf-16-be')).ljust(31, b'\0') + bytes([5])),
    sealed('pvd'),
    ('rvds:1', 24, 9, b'\x08LinuxUDF'),
    ('avdp', 20, 4, 96),
    ('avdp', 28, 4, 2912),
    ('pvd', 0, 2, 1),
    ('lvd', 212, 4, 512),
    ('lvd', 240, 2, 513),
    ('pvd', 72, 1, 8),
    holds(lambda i: all(c in b"0123456789abcdefABCDEF" for c in i.get("pvd")[73:89]) and i.get("pvd")[89:97] == b"LinuxUDF"),
]
