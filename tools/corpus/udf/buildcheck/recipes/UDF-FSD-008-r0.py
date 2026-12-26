# base: fresh image of mkudffs defaults (4 MiB); variant 1/1
CASE = 'UDF-FSD-008'; ROUTE = 0
HOST = r'''
truncate -s 4M img.img; $MKUDFFS img.img
'''
EDITS = [
    {'structure': 'fileSetDesc', 'field': 'fileSetNum', 'offset': 40, 'size': 4, 'value': 1, 'at': 'fsd'},
    {'structure': 'fileSetDesc', 'field': 'fileSetDescNum', 'offset': 44, 'size': 4, 'value': 1, 'at': 'fsd'},
]
CHECKSUM = 'recompute'

def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')
def tagged(loc, base=0):
    """tag CRC and checksum of the descriptor at byte `base` of the locator's structure are right"""
    def sub(i):
        return i.get(loc)[base:]
    return [(loc, base + 8, 2, lambda i: crc(sub(i)[16:16 + le(sub(i), 10, 2)])),
            (loc, base + 4, 1, lambda i: (sum(sub(i)[:4]) + sum(sub(i)[5:16])) & 0xFF)]
def holds(cond):
    # a claim no single field holds: the anchor's tag identifier 2 when true, 0xFFFF expected when false
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0xFFFF)
CHECKS = [('fsd', 40, 4, 1), ('fsd', 44, 4, 1), ('fsd', 28, 2, 3), ('fsd', 30, 2, 3), ('fsd', 32, 4, 1), ('fsd', 36, 4, 1)] + tagged('fsd')
