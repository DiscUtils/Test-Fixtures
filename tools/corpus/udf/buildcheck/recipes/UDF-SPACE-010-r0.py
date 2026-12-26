CASE = 'UDF-SPACE-010'; ROUTE = 0
def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')
# holds(c): check ('pd', 0, 2, holds(c)) passes when c is true (PD tag ident 5)
def holds(cond):
    return lambda i: 5 if cond(i) else 0
# about 8 MiB: 4096 blocks of 2048
HOST = '$MKUDFFS --blocksize=2048 --media-type=hd --space=unallocbitmap --new-file img.img 4096'
def plen(i):
    return le(i.get('pd'), 192)
def clear(i):
    s = i.get('sbd')
    b = i.block(le(i.get('pd'), 188) + le(i.get('pd'), 68))
    return {n for n in range(le(s, 16)) if not b[24 + n // 8] >> (n % 8) & 1}
# bitmap block, file set descriptor, root ICB, stream directory ICB
def allocated(i):
    f = i.fsd()
    return {le(i.get('pd'), 68), le(i.get('lvd'), 252), le(f, 404), le(f, 468)}
CHECKS = [
    ('lvd', 212, 4, 2048),
    ('pd', 64, 4, 2048),               # one block
    ('sbd', 0, 2, 264),
    ('sbd', 16, 4, plen),
    ('sbd', 20, 4, lambda i: (plen(i) + 7) // 8),
    ('pd', 0, 2, holds(lambda i: 24 + (plen(i) + 7) // 8 <= i.bs)),
    ('pd', 0, 2, holds(lambda i: plen(i) % 8 == 0)),
    ('pd', 0, 2, holds(lambda i: clear(i) == allocated(i))),
]
