CASE = 'UDF-FE-011'; ROUTE = 0
HOST = '$MKUDFFS --vat --udfrev=0x0201 --new-file img.img 4096'
def vat_is_last(i):
    last = next(n for n in range(i.nblocks - 1, 0, -1) if any(i.block(n)))
    return i.block(last) == i.vatfe()
CHECKS = [
    ('vatfe', 0, 2, 266),
    ('vatfe', 27, 1, 248),
    ('vatfe', 48, 2, 0),
    ('vatfe', 0, 2, lambda i: 266 if vat_is_last(i) else 0),     # in the last recorded block
]
