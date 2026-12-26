CASE = 'UDF-SPACE-027'; ROUTE = 1
# 16 MiB image chosen; <N>=2 as written
HOST = 'truncate -s 16M img.img; $MKUDFFS --spartable=2 --sparspace=1024 --packetlen=32 img.img'
def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')
# holds(c): check ('pd', 0, 2, holds(c)) passes when c is true (PD tag ident 5)
def holds(cond):
    return lambda i: 5 if cond(i) else 0
def plen(i):
    return le(i.get('pd'), 192)
def outside(i):
    start, end = le(i.get('pd'), 188), le(i.get('pd'), 188) + plen(i)
    m = i.pmap(0)
    spots = []
    for t in range(m[42]):
        spots.append(le(m, 48 + 4 * t))
        s = i.sparing_table(t)
        spots += [le(s, 60 + 8 * k) for k in range(le(s, 48, 2))]
    return all(x + 31 < start or x >= end for x in spots)
CHECKS = [
    ('pmap:0', 0, 1, 2), ('pmap:0', 5, 23, b'*UDF Sparable Partition'),
    ('pd', 64, 4, ('ne', 0)), ('pd', 56, 4, 0),
    ('sbd', 0, 2, 264),
    ('sbd', 16, 4, plen),
    ('sbd', 20, 4, lambda i: (plen(i) + 7) // 8),
    ('pd', 0, 2, holds(outside)),      # sparing tables and areas outside the partition
]
CHECKS += [
    ('pmap:0', 40, 2, 32), ('pmap:0', 42, 1, 2), ('pmap:0', 44, 4, 312),
    ('st:0', 48, 2, 32), ('st:1', 48, 2, 32),
    ('pd', 0, 2, holds(lambda i: le(i.get('pd'), 188) % 32 == 0 and le(i.pmap(0), 48) % 32 == 0 and le(i.pmap(0), 52) % 32 == 0)),
]
