CASE = 'UDF-NAME-030'; ROUTE = 2
HOST = 'truncate -s 8M img.img; $MKUDFFS --utf8 --vid="$(printf \'caf\\303\\251caf\\303\\251caf\\303\\251caf\\303\\251\')" img.img'
CHECKS = [
    ('pvd', 24, 31, (b'\x08' + b'caf\xe9' * 4).ljust(31, b'\x00')),
    ('pvd', 55, 1, 17),
]
