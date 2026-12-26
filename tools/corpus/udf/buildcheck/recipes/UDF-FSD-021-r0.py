CASE = 'UDF-FSD-021'; ROUTE = 0
def le(b, o, n):
    return int.from_bytes(b[o:o + n], 'little')
def sdir(i):
    f = i.fsd()
    ref = le(f, 472, 2)
    return i.entry(ref, le(f, 468, 4)), ref

# both revisions the record varies over: img.img 2.01 (the default), a.img 2.00
HOST = 'for n in img:0x0201 a:0x0200; do truncate -s 4M ${n%:*}.img; $MKUDFFS --udfrev=${n#*:} ${n%:*}.img; done'
def stream(i):
    fe = sdir(i)[0]
    if fe[27] != 13:
        return fe[27]
    if le(fe, 0, 2) != 266:
        return le(fe, 0, 2)
    return 256 if le(fe, 200, 8) == 0 else 1     # 1: uniqueID not 0
CHECKS = []
for p, rev in (('', 0x0201), ('a!', 0x0200)):
    CHECKS += [
        (p + 'lvd', 240, 2, rev),
        (p + 'fsd', 464, 4, lambda i: i.bs),
        (p + 'fsd', 468, 4, lambda i: le(i.get('lvd'), 252, 4) + 1),
        (p + 'fsd', 472, 2, 0),
        (p + 'fsd', 0, 2, stream),                       # type 13 EFE, uniqueID 0
    ]
