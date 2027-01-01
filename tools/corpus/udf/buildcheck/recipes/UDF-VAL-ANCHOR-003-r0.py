# base UDF-BASE-003, N = 4096. HOST copies block 256 to 512 (the editor's set cannot); the record's tag
# checksum edit is the recompute, and a zeroed block stays zero under it
CASE = 'UDF-VAL-ANCHOR-003'; ROUTE = 0
HOST = r'''
$MKUDFFS --new-file img.img 4096
dd if=img.img of=img.img bs=512 skip=256 seek=512 count=1 conv=notrunc 2>/dev/null
'''
EDITS = [
    {'structure': 'anchorVolDescPtr copy at sector 512', 'field': 'descTag.tagLocation', 'offset': 12, 'size': 4, 'value': 512, 'at': 'anchor:512'},
    {'structure': 'anchorVolDescPtr at sector 256', 'field': 'whole descriptor', 'offset': 0, 'size': 512, 'value': bytes(512), 'at': 'anchor:256'},
    {'structure': 'anchorVolDescPtr at sector 3839', 'field': 'whole descriptor', 'offset': 0, 'size': 512, 'value': bytes(512), 'at': 'anchor:3839'},
    {'structure': 'anchorVolDescPtr at sector 4095', 'field': 'whole descriptor', 'offset': 0, 'size': 512, 'value': bytes(512), 'at': 'anchor:4095'},
]
CHECKSUM = 'recompute'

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
def free(i, n):
    n -= num(i.get('pd'), 188, 4)
    return i.get('sbd')[24 + n // 8] >> (n % 8) & 1
CHECKS = [
    ('avdp:512', 0, 2, 2),
    ('avdp:512', 12, 4, 512),
    ('lvd', 212, 4, 512),
    ('avdp:512', 0, 2, lambda i: 2 if not any(i.block(256)) else 0),
    ('avdp:512', 0, 2, lambda i: 2 if not any(i.block(3839)) else 0),
    ('avdp:512', 0, 2, lambda i: 2 if not any(i.block(4095)) else 0),
    ('avdp:512', 0, 2, lambda i: 2 if free(i, 512) else 0),      # no structure of the base lay there
    *tags('avdp:512'),
]
