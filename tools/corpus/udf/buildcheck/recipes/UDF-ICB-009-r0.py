CASE = 'UDF-ICB-009'; ROUTE = 0
HOST = 'truncate -s 8M img.img; $MKUDFFS --blocksize=2048 img.img'
CHECKS = [
    ('lvd', 212, 4, 2048),
    ('fe:/', 28, 4, 0),                           # parentICBLocation block
    ('fe:/', 32, 2, 0),                           # parentICBLocation partition
]
