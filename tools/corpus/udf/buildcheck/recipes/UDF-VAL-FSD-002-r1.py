CASE = 'UDF-VAL-FSD-002'; ROUTE = 1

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
# img: domainFlags 0x01 (hard); soft: 0x02; both: 0x03; dirty: regid flags 0x01 (the record's other form)
HOST = r'''truncate -s 4M img.img; $MKUDFFS img.img
for n in soft both dirty; do cp img.img $n.img; done'''
EDITS = [
    {'structure': 'fileSetDesc', 'field': 'domainIdent.suffix.domainFlags', 'offset': 442, 'size': 1, 'value': 1, 'at': 'fsd'},
]
EDITS += [dict(EDITS[0], value=2, image='soft'), dict(EDITS[0], value=3, image='both'),
          dict(EDITS[0], field='domainIdent.flags', offset=416, value=1, image='dirty')]
CHECKSUM = 'recompute'

CHECKS = [
    ('fsd', 442, 1, 1),
    ('fsd', 416, 1, 0),
    ('fsd', 417, 19, b'*OSTA UDF Compliant'),
    sealed('fsd'),
    ('lvd', 242, 1, 0),
    ('pd', 184, 4, 4),
]
for name, dirty, domain in (('soft', 0, 2), ('both', 0, 3), ('dirty', 1, 0)):
    CHECKS += [(name + '!fsd', 416, 1, dirty), (name + '!fsd', 442, 1, domain), (name + '!fsd', 417, 19, b'*OSTA UDF Compliant'),
               (name + '!' + CHECKS[3][0], *CHECKS[3][1:])]
