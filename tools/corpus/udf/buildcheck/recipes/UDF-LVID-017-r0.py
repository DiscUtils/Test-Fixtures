CASE = 'UDF-LVID-017'; ROUTE = 0
# base UDF-LVID-001 (the HOST of its recipe)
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
truncate -s 8M img.img; $MKUDFFS img.img
'''
EDITS = [
    {'structure': 'genericDesc of the last LVID', 'field': 'impUse.numFiles', 'offset': 120, 'size': 4, 'value': 4294967295, 'at': 'lvid'},
    {'structure': 'genericDesc of the last LVID', 'field': 'impUse.numDirs', 'offset': 124, 'size': 4, 'value': 4294967295, 'at': 'lvid'},
]
CHECKSUM = 'recompute'
CHECKS = [('lvid', 72, 4, 1), ('lvid', 76, 4, 46), ('lvid', 120, 4, 0xFFFFFFFF), ('lvid', 124, 4, 0xFFFFFFFF), sealed('lvid')]
