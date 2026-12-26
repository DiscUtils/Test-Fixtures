CASE = 'UDF-FTYPE-014'; ROUTE = 0
def le(b, o, n):
    return int.from_bytes(b[o:o + n], 'little')
def sdir(i):
    f = i.fsd()
    ref = le(f, 472, 2)
    return i.entry(ref, le(f, 468, 4)), ref

HOST = 'truncate -s 4M img.img; $MKUDFFS img.img'
CHECKS = [
    ('fsd', 468, 4, lambda i: le(i.get('lvd'), 252, 4) + 1),
    ('fsd', 0, 2, lambda i: 256 if sdir(i)[0][27] == 13 else sdir(i)[0][27]),
    ('fsd', 0, 2, lambda i: 256 if le(sdir(i)[0], 0, 2) == 266 else le(sdir(i)[0], 0, 2)),   # EFE
]
