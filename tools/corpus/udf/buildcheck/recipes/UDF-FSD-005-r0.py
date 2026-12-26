CASE = 'UDF-FSD-005'; ROUTE = 0
def le(b, o, n):
    return int.from_bytes(b[o:o + n], 'little')
def sdir(i):
    f = i.fsd()
    ref = le(f, 472, 2)
    return i.entry(ref, le(f, 468, 4)), ref

HOST = 'truncate -s 4M img.img; $MKUDFFS --udfrev=0x0201 img.img'
CHECKS = [
    ('fsd', 464, 4, lambda i: i.bs),
    ('fsd', 468, 4, lambda i: le(i.get('lvd'), 252, 4) + 1),
    ('fsd', 472, 2, 0),
    ('fsd', 0, 2, lambda i: 256 if sdir(i)[0][27] == 13 else sdir(i)[0][27]),   # stream directory, type 13
]
