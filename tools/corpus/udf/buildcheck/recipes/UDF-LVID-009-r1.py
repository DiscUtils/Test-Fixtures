CASE = 'UDF-LVID-009'; ROUTE = 1
# base: UDF-LVID-001-r0
def le(b): return int.from_bytes(b, 'little')
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def csum(b): return (sum(b[:4]) + sum(b[5:16])) & 0xFF
def sealed(loc):     # CRC and tag checksum recomputed
    return [(loc, 8, 2, lambda i: crc(i.get(loc)[16:16 + le(i.get(loc)[10:12])])), (loc, 4, 1, lambda i: csum(i.get(loc)))]
def blk(i, n): return i.block(i.pstart(0) + n)            # block n of partition 0
def good(b): return b[4] == csum(b) and le(b[8:10]) == crc(b[16:16 + le(b[10:12])])
def holds(f): return ('avdp', 0, 2, lambda i: 2 if f(i) else 0)     # a claim over blocks no locator reaches (2: it holds)
HOST = r'''
truncate -s 8M img.img; $MKUDFFS img.img
'''
EDITS = [
    {'structure': 'logicalVolIntegrityDesc of the last LVID', 'field': 'recordingDateAndTime', 'offset': 16, 'size': 12, 'value': b'\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00', 'at': 'lvid'},
]
CHECKSUM = 'recompute'
CHECKS = [
    ('lvid', 16, 12, bytes(12)),
    ('lvid', 28, 4, 1),
    *sealed('lvid'),
]
