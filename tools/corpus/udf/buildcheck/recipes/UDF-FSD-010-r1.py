CASE = 'UDF-FSD-010'; ROUTE = 1
# field edit on mkudffs defaults (revision 2.01); 0x0150 is one of the route's suffix revisions
HOST = r'''
truncate -s 4M img.img; $MKUDFFS img.img
'''
EDITS = [{'structure': 'fileSetDesc (the file set descriptor)', 'field': 'domainIdent.suffix.UDFRevision', 'offset': 440, 'size': 2,
          'value': 0x0150, 'at': 'fsd'}]
CHECKSUM = 'recompute'

def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
CHECKS = [
    ('fsd', 417, 19, b'*OSTA UDF Compliant'),
    ('fsd', 440, 2, 0x0150),
    ('fsd', 8, 2, lambda i: crc(i.get('fsd')[16:16 + int.from_bytes(i.get('fsd')[10:12], 'little')])),     # CRC recomputed
    ('fsd', 4, 1, lambda i: (sum(i.get('fsd')[:4]) + sum(i.get('fsd')[5:16])) & 0xFF),                      # tag checksum
]
