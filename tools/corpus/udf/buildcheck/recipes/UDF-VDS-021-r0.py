CASE = 'UDF-VDS-021'; ROUTE = 0
# 3072 blocks (the record choice): main VDS at block 96, a reserve VDS exists
# the block copy 101 -> 100 is done in HOST; the edit is the tag location of the copy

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
$MKUDFFS --new-file img.img 3072
dd if=img.img of=img.img bs=512 skip=101 seek=100 count=1 conv=notrunc
'''
EDITS = [
    {'structure': 'impUseVolDesc position (now the copied TD)', 'field': 'descTag.tagLocation', 'offset': 12, 'size': 4, 'value': 100, 'at': 'sector:100'},
]
CHECKSUM = 'recompute'
CHECKS = [
    ('seq:0', 0, 2, 1),
    ('seq:1', 0, 2, 6),
    ('seq:2', 0, 2, 5),
    ('seq:3', 0, 2, 7),
    ('seq:4', 0, 2, 8),
    ('seq:4', 12, 4, 100),
    *tags('seq:4'),
    ('seq:5', 0, 2, 8),
    ('seq:5', 12, 4, 101),
    ('rseq:4', 0, 2, 4),
]
