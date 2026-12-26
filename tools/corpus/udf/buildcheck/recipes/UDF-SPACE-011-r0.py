CASE = 'UDF-SPACE-011'; ROUTE = 0
def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')
# holds(c): check ('pd', 0, 2, holds(c)) passes when c is true (PD tag ident 5)
def holds(cond):
    return lambda i: 5 if cond(i) else 0
# 256 MiB as the record chooses, sparse, one image per block size
HOST = '''
for b in 512 1024 2048 4096; do truncate -s 256M b$b.img; $MKUDFFS --blocksize=$b --media-type=hd --space=unallocbitmap b$b.img; done
'''
def plen(i):
    return le(i.get('pd'), 192)
def second(i):
    return i.block(le(i.get('pd'), 188) + le(i.get('pd'), 68) + 1)
CHECKS = []
for b, blocks in ((512, 128), (1024, 32), (2048, 8), (4096, 2)):
    p = 'b%d!' % b
    CHECKS += [
        (p + 'lvd', 212, 4, b),
        (p + 'sbd', 0, 2, 264),
        (p + 'sbd', 16, 4, plen),
        (p + 'sbd', 20, 4, lambda i: (plen(i) + 7) // 8),
        (p + 'pd', 64, 4, blocks * b),
        (p + 'pd', 0, 2, holds(lambda i: 24 + (plen(i) + 7) // 8 > i.bs)),
        (p + 'pd', 0, 2, holds(lambda i: plen(i) > (i.bs - 24) * 8 and plen(i) <= i.nblocks - 514)),
        (p + 'pd', 0, 2, holds(lambda i: second(i)[:8] == b'\xff' * 8)),     # bitmap continues in the next block
        (p + 'lvid', 80, 4, ('ne', 0)),
    ]
