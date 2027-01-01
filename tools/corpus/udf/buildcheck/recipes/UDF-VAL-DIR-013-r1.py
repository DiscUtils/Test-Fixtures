CASE = 'UDF-VAL-DIR-013'; ROUTE = 1
def le(b, o, n):
    return int.from_bytes(b[o:o + n], 'little')
def sdir(i):
    f = i.fsd()
    ref = le(f, 472, 2)
    return i.entry(ref, le(f, 468, 4)), ref

HOST = "truncate -s 16M img.img; $MKUDFFS --media-type=cdrw --udfrev=0x0201 img.img"
# each value below stands for the FSD tag (256) when the claim holds, else shows what was found
def ok(got, want):
    return 256 if got == want else got
def parent(i):
    fe, ref = sdir(i)
    o, name, raw = next(i.fids(fe, ref))
    return ok(raw[18], 0x0A) if name == '' else 1
def stype(i):
    return ok(sdir(i)[0][27], 13)
def child(i):
    fe, ref = sdir(i)
    for o, name, raw in i.fids(fe, ref):
        if name == '*UDF Non-Allocatable Space':
            return ok(raw[18], 0x10)
    return 2                                  # no such FID
CHECKS = [('pmap:0', 5, 23, b'*UDF Sparable Partition'), ('fsd', 0, 2, stype), ('fsd', 0, 2, parent), ('fsd', 0, 2, child)]
