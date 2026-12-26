CASE = 'UDF-NAME-013'; ROUTE = 0
CS = b'\x00' + b'OSTA Compressed Unicode'.ljust(63, b'\x00')
HOST = 'truncate -s 8M img.img; $MKUDFFS img.img'
CHECKS = [
    ('pvd', 200, 64, CS),
    ('lvd', 20, 64, CS),
    ('fsd', 48, 64, CS),
    ('fsd', 240, 64, CS),
]
