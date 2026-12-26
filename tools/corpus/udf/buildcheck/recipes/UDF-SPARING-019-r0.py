CASE = 'UDF-SPARING-019'; ROUTE = 0
# Approximation by mkudffs as the route says; 16 MiB (chosen). Windows' own layout is not reproduced.
HOST = '''
for m in dvdrw cdrw; do truncate -s 16M $m.img; $MKUDFFS --media-type=$m $m.img; done
'''
def loc(i, k):
    return int.from_bytes(i.pmap(0)[48 + 4 * k:52 + 4 * k], 'little')
def after_mvds(i):
    a = i.avdp()
    return int.from_bytes(a[20:24], 'little') + int.from_bytes(a[16:20], 'little') // i.bs
def all_unused(t):
    def f(i):
        b = i.sparing_table(t)
        n = int.from_bytes(b[48:50], 'little')
        return 0 if n and all(b[56 + 8 * k:60 + 8 * k] == b'\xff' * 4 for k in range(n)) else 1
    return f
CHECKS = []
for m, plen in (('dvdrw', 16), ('cdrw', 32)):
    p = m + '!'
    CHECKS += [(p + 'pmap:0', 5, 23, b'*UDF Sparable Partition'), (p + 'pmap:0', 40, 2, plen), (p + 'pmap:0', 42, 1, 2),
               (p + 'pmap:0', 48, 4, lambda i: max(loc(i, 0), after_mvds(i))),     # table 0 after the MVDS
               (p + 'pmap:0', 52, 4, lambda i: loc(i, 1) if loc(i, 1) > loc(i, 0) else 0xFFFFFFFF)]
    for t in (0, 1):   # every entry unused (lambda expects tag identifier 0 when so)
        CHECKS.append((p + 'st:%d' % t, 0, 2, all_unused(t)))
# NOT CHECKED table 1 at the last free extent (only that it lies after table 0)
