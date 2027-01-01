CASE = 'UDF-VAL-NAME-015'; ROUTE = 0
WRITER = ('udftools@1.0.0b3',)
HOST = '''
truncate -s 8388608 img.img
$MKUDFFS --blocksize=2048 --vid='abΔc' --lvid='abéc' img.img
'''
CHECKS = [
    ('pvd', 24, 3, b'\x08ab'), ('pvd', 55, 1, 0),
    ('lvd', 84, 3, b'\x08ab'), ('lvd', 211, 1, 0),
    ('vds:4', 116, 3, b'\x08ab'), ('vds:4', 243, 1, 0),
    ('fsd', 112, 3, b'\x08ab'), ('fsd', 239, 1, 0),
]
