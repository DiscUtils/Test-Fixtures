CASE = 'UDF-VAL-ICB-011'; ROUTE = 1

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
# base UDF-VAL-ICB-009 (recipes/UDF-VAL-ICB-009-r0.py)
def after(i):     # block after the root file entry
    f = i.get('fsd')
    return i.pblock(le(f, 408, 2), le(f, 404) + 1)
HOST = r'''truncate -s 8M img.img; $MKUDFFS --strategy=4096 --blocksize=2048 img.img'''
EDITS = [
    {'structure': 'terminalEntry after the file entry of /', 'field': 'descTag.tagIdent', 'offset': 0, 'size': 2, 'value': 261, 'at': 'next:/'},
]
CHECKSUM = 'recompute'

CHECKS = [
    ('lvd', 212, 4, 2048),
    ('fe:/', 20, 2, 4096),
    ('fe:/', 22, 2, 1),
    ('fe:/', 24, 2, 2),
    ('pd', 184, 4, 4),
    holds(lambda i: le(after(i), 0, 2) == 261 and good(after(i))),
    holds(lambda i: after(i)[27] == 11)   # still the terminal entry's body,
]
