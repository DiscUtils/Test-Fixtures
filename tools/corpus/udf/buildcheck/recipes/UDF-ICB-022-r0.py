CASE = 'UDF-ICB-022'; ROUTE = 0
HOST = 'truncate -s 8M img.img; $MKUDFFS img.img'
CHECKS = [
    ('fe:/', 16, 4, 0),
    ('fe:/', 22, 2, 0),
    ('fe:/', 24, 2, 1),
]
