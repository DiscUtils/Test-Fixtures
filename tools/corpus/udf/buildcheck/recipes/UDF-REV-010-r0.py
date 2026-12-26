CASE = 'UDF-REV-010'; ROUTE = 0
# base UDF-REV-004 (the HOST of its recipe)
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
$MKUDFFS --udfrev=0x0201 --new-file img.img 4096
'''
EDITS = [
    {'structure': 'logicalVolDesc, main sequence', 'field': 'domainIdent.identSuffix.UDFRevision', 'offset': 240, 'size': 2, 'value': 336, 'at': 'main:lvd'},
]
CHECKSUM = 'recompute'
CHECKS = [('lvd', 240, 2, 0x0150), ('rvds:6', 240, 2, 0x0201), ('fsd', 440, 2, 0x0201), ('lvidiu', 40, 2, 0x0201),
          ('lvidiu', 42, 2, 0x0201), ('lvidiu', 44, 2, 0x0201), ('lvd', 217, 19, b'*OSTA UDF Compliant'), sealed('lvd'), sealed('rvds:6')]
