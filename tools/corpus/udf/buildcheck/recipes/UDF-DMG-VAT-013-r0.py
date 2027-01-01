CASE = 'UDF-DMG-VAT-013'; ROUTE = 0
# 4096 blocks (chosen). Entry 1 is byte 372 of the VAT file entry: 216 header, 152 VAT header, 4 bytes of entry 0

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
$MKUDFFS --media-type=cdr --udfrev=0x0201 img.img 4096
'''
EDITS = [
    {'structure': 'VAT entries of the VAT file entry', 'field': 'VAT entry of virtual block 1', 'offset': 372, 'size': 4, 'value': b'\x00\x00\x00\x01', 'at': 'vat'},
]
CHECKSUM = 'recompute'
CHECKS = [
    ('vatfe', 0, 2, 266),
    ('vatfe', 27, 1, 248),
    ('vatfe', 34, 2, ('mask', 7, 3)),
    ('vatfe', 208, 4, 0),
    ('vatfe', 56, 8, 160),
    ('vat', 0, 2, 152),
    ('vat', 152, 4, 0),
    ('vat', 156, 4, b'\x00\x00\x00\x01'),
    *tags('vatfe'),
]
