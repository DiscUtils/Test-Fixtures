# base UDF-BASE-003, N = 4096
CASE = 'UDF-DMG-ANCHOR-002'; ROUTE = 0
HOST = r'''
$MKUDFFS --new-file img.img 4096
'''
EDITS = [
    {'structure': 'anchorVolDescPtr at sector 256', 'field': 'whole descriptor', 'offset': 0, 'size': 512, 'value': bytes(512), 'at': 'anchor:256'},
    {'structure': 'anchorVolDescPtr at sector 4095', 'field': 'whole descriptor', 'offset': 0, 'size': 512, 'value': bytes(512), 'at': 'anchor:4095'},
]
CHECKSUM = 'none'

def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def num(b, o, s):
    return int.from_bytes(b[o:o + s], 'little')
def tags(loc, at=0):
    # tag CRC and tag checksum of the descriptor at byte `at` of the located structure
    return [(loc, at + 8, 2, lambda i: crc(i.get(loc)[at + 16:at + 16 + num(i.get(loc), at + 10, 2)])),
            (loc, at + 4, 1, lambda i: (sum(i.get(loc)[at:at + 4]) + sum(i.get(loc)[at + 5:at + 16])) & 0xFF)]
CHECKS = [
    ('avdp:N-256', 0, 2, 2),
    ('avdp:N-256', 12, 4, 3839),
    ('lvd', 212, 4, 512),
    ('avdp:N-256', 0, 2, lambda i: 2 if not any(i.block(256)) else 0),
    ('avdp:N-256', 0, 2, lambda i: 2 if not any(i.block(4095)) else 0),
    *tags('avdp:N-256'),
]
