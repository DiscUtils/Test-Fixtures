# volume identifier "Abc" (chosen); 4 MiB (chosen)
CASE = 'UDF-GRD-NAME-007'; ROUTE = 0
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --vid=Abc img.img
'''
EDITS = [
    {'structure': 'primaryVolDesc', 'field': 'volIdent', 'offset': 55, 'size': 1, 'value': 255, 'at': 'main:pvd'},
]
CHECKSUM = 'recompute'

def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def num(b, o, s=4):
    return int.from_bytes(b[o:o + s], 'little')
def tags(loc, at=0):
    # tag CRC and tag checksum of the descriptor at byte `at` of the located structure
    return [(loc, at + 8, 2, lambda i: crc(i.get(loc)[at + 16:at + 16 + num(i.get(loc), at + 10, 2)])),
            (loc, at + 4, 1, lambda i: (sum(i.get(loc)[at:at + 4]) + sum(i.get(loc)[at + 5:at + 16])) & 0xFF)]
# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def ok(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0)
CHECKS = [
    ('pvd', 0, 2, 1),
    ('pvd', 55, 1, 0xFF),
    ('pvd', 24, 4, b'\x08Abc'),
    ('pvd', 10, 2, 496),
    *tags('pvd'),
    ('rvds:1', 24, 4, b'\x08Abc'),
    ('rvds:1', 55, 1, 4),                  # the reserve copy keeps the good value
    *tags('rvds:1'),
]
