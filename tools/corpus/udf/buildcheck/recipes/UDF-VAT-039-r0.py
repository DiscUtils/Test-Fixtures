CASE = 'UDF-VAT-039'; ROUTE = 0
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
# base UDF-VAT-018 route 0, built here; the data block has no tag, so HOST writes it and EDITS only the VAT file entry
HOST = r'''truncate -s 4M img.img; $MKUDFFS --media-type=cdr --udfrev=0x0150 --blocksize=2048 --minblocks=2048 img.img
python3 -I - <<'XEOF'
d = bytearray(open('img.img', 'rb').read())
def le(o, n=4): return int.from_bytes(d[o:o + n], 'little')
def put(o, v, n=4): d[o:o + n] = v.to_bytes(n, 'little')
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
BS = 2048
a = 256 * BS
loc = le(a + 20)
pd = next(b * BS for b in range(loc, loc + le(a + 16) // BS) if le(b * BS, 2) == 5)
P = le(pd + 188)
o = len(d) - BS
assert le(o, 2) == 261 and le(o + 168) == 220 and le(o + 56, 8) == 44, 'the last block is not the VAT file entry of the record'
V = len(d) // BS - 1 - P
data = (P + V - 1) * BS
assert d[data:data + BS] == bytes(BS), 'block V-1 is not free'
d[data:data + 44] = d[o + 396:o + 440]
put(o + 34, (le(o + 34, 2) & ~7) | 1, 2)
put(o + 64, 1, 8)
put(o + 172, 16)
d[o + 396:o + 412] = (44).to_bytes(4, 'little') + (V - 1).to_bytes(4, 'little') + bytes(8)
d[o + 412:o + 440] = bytes(28)
put(o + 10, 396, 2)
put(o + 8, crc(d[o + 16:o + 16 + 396]), 2)
d[o + 4] = (sum(d[o:o + 4]) + sum(d[o + 5:o + 16])) & 0xFF
data = (P + V - 1) * BS
assert le(data + 8 + 24, 2) == 0x0150
d[data + 12:data + 48] = bytes(d[data + 8:data + 44])
put(data + 8, 0xFFFFFFFF)
open('img.img', 'wb').write(d)
XEOF
'''
EDITS = [
    {'structure': 'fileEntry of the VAT file entry', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 48, 'at': 'vat'},
    {'structure': 'allocation descriptors of the VAT file entry', 'field': 'long_ad 0 extLength', 'offset': 396, 'size': 4, 'value': 48, 'at': 'vat'},
]
CHECKSUM = 'recompute'
CHECKS = [
    ('vatfe', 27, 1, 0), ('vatfe', 34, 2, ('mask', 7, 1)), ('vatfe', 56, 8, 48), ('vatfe', 396, 4, 48), ('vatfe', 10, 2, 396),
    sealed('vatfe'),
    holds(lambda i: len(i.vatdata()) == 48),
    ('vat', 8, 4, 0xFFFFFFFF),
    ('vat', 13, 22, b'*UDF Virtual Alloc Tbl'),
    ('vat', 44, 4, 0xFFFFFFFF),
    ('fe:/', 0, 2, 261), ('fe:/', 48, 2, 1), ('nfids:/', 0, 4, 1),
]
