CASE = 'UDF-SPACE-002'; ROUTE = 0
def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')
# holds(c): check ('pd', 0, 2, holds(c)) passes when c is true (PD tag ident 5)
def holds(cond):
    return lambda i: 5 if cond(i) else 0
HOST = 'truncate -s 8M img.img; $MKUDFFS --media-type=hd --space=unalloctable img.img'
def use(i):
    return i.block(le(i.get('pd'), 188) + le(i.get('pd'), 60))
CHECKS = [
    ('pd', 56, 4, lambda i: i.bs),     # extLength = B
    ('pd', 64, 4, 0),
    ('pd', 0, 2, holds(lambda i: le(use(i), 0, 2) == 263 and i.tag_ok(use(i), 263))),
    ('pd', 0, 2, holds(lambda i: le(use(i), 20, 2) == 4)),        # strategy 4
    ('pd', 0, 2, holds(lambda i: use(i)[27] == 1)),               # file type USE
    ('pd', 0, 2, holds(lambda i: le(use(i), 34, 2) & 7 == 0)),    # short_ad
    ('pd', 0, 2, holds(lambda i: le(use(i), 36) >= 8 and le(use(i), 40) >> 30 == 1)),   # first extent type 1
]
