CASE = 'UDF-SPACE-007'; ROUTE = 0
def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')
# holds(c): check ('pd', 0, 2, holds(c)) passes when c is true (PD tag ident 5)
def holds(cond):
    return lambda i: 5 if cond(i) else 0
HOST = 'truncate -s 8M img.img; $MKUDFFS --media-type=hd --space=freedtable img.img'
def use(i):
    return i.block(le(i.get('pd'), 188) + le(i.get('pd'), 84))
CHECKS = [
    ('pd', 80, 4, lambda i: i.bs),     # freed space table
    ('pd', 56, 4, 0), ('pd', 64, 4, 0), ('pd', 88, 4, 0),
    ('pd', 0, 2, holds(lambda i: i.tag_ok(use(i), 263))),
]
