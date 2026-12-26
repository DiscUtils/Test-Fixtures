CASE = 'UDF-PMAP-013'; ROUTE = 0
def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')
# holds(c): check ('pd', 0, 2, holds(c)) passes when c is true (PD tag ident 5)
def holds(cond):
    return lambda i: 5 if cond(i) else 0
HOST = '$MKUDFFS --vat --new-file img.img 4096'
def npd(i):
    a = i.avdp()
    n, loc = le(a, 16) // i.bs, le(a, 20)
    return sum(1 for k in range(n) if i.tag_ok(i.block(loc + k), 5))
CHECKS = [
    ('lvd', 268, 4, 2),
    ('pmap:0', 0, 1, 1), ('pmap:0', 4, 2, 0),
    ('pmap:1', 0, 1, 2), ('pmap:1', 5, 22, b'*UDF Virtual Partition'), ('pmap:1', 38, 2, 0),
    ('pd', 22, 2, 0),
    ('pd', 0, 2, holds(lambda i: npd(i) == 1)),       # one partition descriptor
    ('vatfe', 27, 1, 248),                            # VAT 2.00 form
]
