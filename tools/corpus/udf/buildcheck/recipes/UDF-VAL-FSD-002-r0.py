CASE = 'UDF-VAL-FSD-002'; ROUTE = 0
HOST = 'truncate -s 4M img.img; $MKUDFFS --read-only img.img'
CHECKS = [
    ('fsd', 442, 1, 0x02),                     # soft write protect only
    ('fsd', 416, 1, 0),                        # not dirty
    ('lvd', 242, 1, 0x02),
    ('pd', 184, 4, 1),                         # access type read-only
]
