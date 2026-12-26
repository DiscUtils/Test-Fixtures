CASE = 'UDF-UNIQUE-008'; ROUTE = 0
HOST = 'truncate -s 4M img.img; $MKUDFFS img.img'
def stream_id(i):
    f = i.fsd()
    fe = i.entry(int.from_bytes(f[472:474], 'little'), int.from_bytes(f[468:472], 'little'))
    return int.from_bytes(fe[200:208], 'little')
CHECKS = [
    ('lvid', 40, 8, 16),
    ('fe:/', 0, 2, 266), ('fe:/', 200, 8, 0),
    ('fsd', 464, 4, ('ne', 0)),                           # stream directory present at rev >= 2.00
    ('avdp', 12, 4, lambda i: 256 if stream_id(i) == 0 else 0xFFFFFFFF),   # its uniqueID is 0
]
