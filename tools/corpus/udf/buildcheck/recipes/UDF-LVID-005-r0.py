CASE = 'UDF-LVID-005'; ROUTE = 0
HOST = 'truncate -s 8M img.img; $MKUDFFS img.img'
CHECKS = [
    ('lvid', 72, 4, 1),
    ('lvd', 268, 4, 1),
    ('lvid', 80, 4, ('ne', 0xFFFFFFFF)),           # freeSpaceTable[0] filled
    ('lvid', 80, 4, ('ne', 0)),
    ('lvid', 84, 4, lambda i: int.from_bytes(i.get('pd')[192:196], 'little')),   # sizeTable[0]
    ('lvid', 124, 4, 1), ('lvid', 128, 2, 0x0201),  # impl use at 88: its numDirs (36) and minUDFReadRev (40)
]
