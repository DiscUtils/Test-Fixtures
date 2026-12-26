CASE = 'UDF-SPARING-004'; ROUTE = 0
# N = 1, 16, 64, 128; 16 MiB (8192 blocks of 2048, the record's minimum)
HOST = '''
for n in 1 16 64 128; do truncate -s 16M p$n.img; $MKUDFFS --media-type=cdrw --sparspace=128 --udfrev=0x0150 --packetlen=$n p$n.img; done
'''
CHECKS = []
def aligned(off, n):
    # the value itself when it is a multiple of n, else the next multiple (so the check fails)
    return lambda i: -(-int.from_bytes(i.pmap(0)[off:off + 4], 'little') // n) * n

def mapped(img, t, n, step):
    return lambda i: int.from_bytes(i.sparing_table(t)[60:64], 'little') + step * n
def unused(name, tables, entries, step):
    for t in range(tables):
        for n in range(entries):
            CHECKS.append((name + 'st:%d' % t, 56 + 8 * n, 4, 0xFFFFFFFF))
            if n:
                CHECKS.append((name + 'st:%d' % t, 60 + 8 * n, 4, mapped(name, t, n, step)))

for n in (1, 16, 64, 128):
    p = 'p%d!' % n
    e = 128 // n
    CHECKS += [(p + 'pmap:0', 40, 2, n), (p + 'pmap:0', 42, 1, 2), (p + 'pmap:0', 44, 4, 56 + 8 * e),
               (p + 'st:0', 48, 2, e), (p + 'st:1', 48, 2, e),
               (p + 'pmap:0', 48, 4, aligned(48, n)), (p + 'pmap:0', 52, 4, aligned(52, n)),
               (p + 'st:0', 60, 4, lambda i, n=n: -(-int.from_bytes(i.sparing_table(0)[60:64], 'little') // n) * n)]
    unused(p, 2, e, n)
