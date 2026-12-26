CASE = 'UDF-FSD-007'; ROUTE = 0
HOST = 'truncate -s 4M img.img; $MKUDFFS img.img'
CHECKS = [('fsd', 32, 4, 1), ('fsd', 36, 4, 1)]
