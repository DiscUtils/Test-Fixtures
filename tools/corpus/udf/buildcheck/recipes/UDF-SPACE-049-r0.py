CASE = 'UDF-SPACE-049'; ROUTE = 0
HOST = 'truncate -s 8M img.img; $MKUDFFS img.img'
CHECKS = [
    ('lvid', 72, 4, 1),                # one partition: implementation use at byte 88
    ('lvidiu', 32, 4, 0), ('lvidiu', 36, 4, 1),
    ('lvid', 120, 4, 0), ('lvid', 124, 4, 1),
]
