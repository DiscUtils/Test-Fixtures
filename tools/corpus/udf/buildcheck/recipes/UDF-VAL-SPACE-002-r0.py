CASE = 'UDF-VAL-SPACE-002'; ROUTE = 0
def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')
# holds(c): check ('pd', 0, 2, holds(c)) passes when c is true (PD tag ident 5)
def holds(cond):
    return lambda i: 5 if cond(i) else 0
HOST = 'truncate -s 8M img.img; $MKUDFFS --space=unallocbitmap img.img'
def weight(i):
    p = i.get('pd')
    n, blk = le(p, 64) // i.bs, le(p, 188) + le(p, 68)
    d = i.block(blk, n)
    bits = int.from_bytes(d[24:24 + le(d, 20)], 'little') & ((1 << le(d, 16)) - 1)
    return bin(bits).count('1')
CHECKS = [
    ('lvid', 80, 4, weight),           # freeSpaceTable[0] = bitmap weight
    ('lvid', 80, 4, ('ne', 0)),
]
