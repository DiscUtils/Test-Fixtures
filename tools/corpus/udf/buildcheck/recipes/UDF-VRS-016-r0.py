CASE = 'UDF-VRS-016'; ROUTE = 0
def le(b, o=0, n=4):
    return int.from_bytes(b[o:o + n], 'little')
def crc16(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def good(b):
    """tag checksum and descriptor CRC of the descriptor at b[0] are right"""
    n = le(b, 10, 2)
    return (sum(b[:4]) + sum(b[5:16])) & 0xFF == b[4] and 16 + n <= len(b) and crc16(b[16:16 + n]) == le(b, 8, 2)
# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def ok(cond, img=''):
    return (img + 'avdp', 0, 2, lambda i: 2 if cond(i) else 0)
def sealed(loc, at=0, img=''):
    return ok(lambda i: good(i.get(loc)[at:]), img)
HOST = r'''
$MKUDFFS --new-file --blocksize=2048 --udfrev=0x0201 img.img 2048
'''
EDITS = [
    {'structure': 'volStructDesc at slot 0 (byte 32768)', 'field': 'structVersion', 'offset': 6, 'size': 1, 'value': 0, 'at': 'vrs:0'},
    {'structure': 'volStructDesc at slot 1 (byte 34816)', 'field': 'structVersion', 'offset': 6, 'size': 1, 'value': 2, 'at': 'vrs:1'},
    {'structure': 'volStructDesc at slot 2 (byte 36864)', 'field': 'structVersion', 'offset': 6, 'size': 1, 'value': 0, 'at': 'vrs:2'},
]
CHECKSUM = 'none'
def vsd(k, typ, ident, ver):
    o = 32768 + 2048 * k
    return ok(lambda i: i.d[o:o + 7] == bytes([typ]) + ident + bytes([ver]))
def zero(a, b):
    return ok(lambda i: i.d[a:b] == bytes(b - a))
CHECKS = [vsd(0, 0, b'BEA01', 0), vsd(1, 0, b'NSR03', 2), vsd(2, 0, b'TEA01', 0), zero(38912, 40960), ('avdp', 20, 4, 96)]
