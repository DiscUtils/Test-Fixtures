CASE = 'UDF-LVID-007'; ROUTE = 0
HOST = 'truncate -s 8M img.img; $MKUDFFS img.img'
CHECKS = [
    ('lvid', 72, 4, 1),
    ('lvid', 76, 4, 46),
    ('lvid', 89, 12, b'*Linux UDFFS'),
    ('lvid', 101, 11, bytes(11)),
    ('lvid', 120, 4, 0),
    ('lvid', 124, 4, 1),
    ('lvid', 128, 2, 0x0201),
    ('lvid', 130, 2, 0x0201),
    ('lvid', 132, 2, 0x0201),
]
