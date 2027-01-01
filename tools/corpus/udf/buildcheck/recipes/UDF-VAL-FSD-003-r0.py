CASE = 'UDF-VAL-FSD-003'; ROUTE = 0
WRITER = ('udftools@1.0.0b1',)
# text "TESTSET" (7 characters), image 4096 blocks of 2048 bytes: both chosen
HOST = '''
truncate -s 8388608 img.img
$MKUDFFS --fsid=TESTSET img.img
'''
def crc_ok(i):
    b, c = i.fsd(), 0
    for x in b[16:16 + int.from_bytes(b[10:12], 'little')]:
        c ^= x << 8
        for _ in range(8):
            c = ((c << 1) ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
CHECKS = [
    ('fsd', 304, 8, b'\x08TESTSET'),
    ('fsd', 335, 1, 0),                            # fileSetIdent[31]
    ('fsd', 336, 32, bytes(32)),                   # copyrightFileIdent
    ('fsd', 368, 32, bytes(32)),                   # abstractFileIdent
    ('fsd', 431, 1, 8),                            # the d-string length byte
    ('fsd', 416, 15, bytes(15)),                   # domainIdent bytes overwritten
    ('fsd', 417, 19, ('ne', int.from_bytes(b'*OSTA UDF Compliant', 'little'))),
    ('fsd', 440, 2, ('ne', 0)),                    # domain suffix intact
    ('fsd', 8, 2, crc_ok),
]
