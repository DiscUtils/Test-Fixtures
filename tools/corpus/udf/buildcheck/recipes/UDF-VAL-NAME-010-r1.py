CASE = 'UDF-VAL-NAME-010'; ROUTE = 1
HOST = 'truncate -s 8M img.img; $MKUDFFS --u16 --vid=ab img.img'
CHECKS = [
    ('pvd', 24, 31, b'\x10ab'.ljust(31, b'\x00')),
    ('pvd', 55, 1, 3),
]
