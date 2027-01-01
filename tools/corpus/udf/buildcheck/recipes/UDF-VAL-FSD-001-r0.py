CASE = 'UDF-VAL-FSD-001'; ROUTE = 0
HOST = 'truncate -s 4M img.img; $MKUDFFS img.img'
def le(b, o, n):
    return int.from_bytes(b[o:o + n], 'little')
def afterbitmap(i):
    p = i.get('pd')
    return le(p, 68, 4) + -(-(le(p, 64, 4) & 0x3FFFFFFF) // i.bs)
CHECKS = [
    ('fsd', 0, 2, 256),
    ('lvd', 248, 4, lambda i: i.bs), ('lvd', 256, 2, 0),
    ('lvd', 252, 4, afterbitmap),
    ('fsd', 400, 4, lambda i: i.bs), ('fsd', 408, 2, 0),
    ('fe:/', 27, 1, 4),                        # the root ICB has a real location
]
