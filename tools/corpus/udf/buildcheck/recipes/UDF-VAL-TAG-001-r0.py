CASE = 'UDF-VAL-TAG-001'; ROUTE = 0
# 4 MiB (chosen). The third record edit (the tag checksum) is what `recompute` does; the CRC of 0 bytes is 0, the value set.

def le(b): return int.from_bytes(b, 'little')
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def csum(b): return (sum(b[:4]) + sum(b[5:16])) & 0xFF
def good(b): return b[4] == csum(b) and le(b[8:10]) == crc(b[16:16 + le(b[10:12])])
def tags(loc):     # tag CRC and tag checksum of the located descriptor
    return [(loc, 8, 2, lambda i: crc(i.get(loc)[16:16 + le(i.get(loc)[10:12])])), (loc, 4, 1, lambda i: csum(i.get(loc)))]
def holds(f): return ('avdp', 0, 2, lambda i: 2 if f(i) else 0)     # a claim no locator reaches (2: it holds)
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --media-type=hd img.img
'''
EDITS = [
    {'structure': 'primaryVolDesc (main, position 0)', 'field': 'descTag.descCRC', 'offset': 8, 'size': 2, 'value': 0, 'at': 'main:pvd'},
    {'structure': 'primaryVolDesc (main, position 0)', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 0, 'at': 'main:pvd'},
]
CHECKSUM = 'recompute'
CHECKS = [
    ('seq:0', 0, 2, 1),
    ('seq:0', 8, 2, 0),
    ('seq:0', 10, 2, 0),
    ('seq:0', 4, 1, lambda i: csum(i.get('seq:0'))),
    ('rseq:0', 0, 2, 1),
    ('rseq:0', 10, 2, ('ne', 0)),
    *tags('rseq:0'),
]
