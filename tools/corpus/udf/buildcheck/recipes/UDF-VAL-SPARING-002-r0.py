CASE = 'UDF-VAL-SPARING-002'; ROUTE = 0
# N = 1..4, one image each, 8 MiB (chosen)
HOST = '''
for n in 1 2 3 4; do truncate -s 8M n$n.img; $MKUDFFS --spartable=$n --udfrev=0x0150 n$n.img; done
'''
def loc(i, k):
    return int.from_bytes(i.pmap(0)[48 + 4 * k:52 + 4 * k], 'little')
def after_mvds(i):
    a = i.avdp()
    return int.from_bytes(a[20:24], 'little') + int.from_bytes(a[16:20], 'little') // i.bs
def placed(i, n):
    size = -(-int.from_bytes(i.pmap(0)[44:48], 'little') // i.bs)
    locs = sorted(loc(i, k) for k in range(n))
    end = i.nblocks - 1                           # the last anchor
    first = [x for x in locs if after_mvds(i) <= x < 256 - size]
    rest = [end - size] * (n > 1) + [256 - size] * (n > 2) + [end - 256 + 1] * (n > 3)
    return len(first) == 1 and sorted(first + rest) == locs
CHECKS = []
for n in (1, 2, 3, 4):
    p = 'n%d!' % n
    CHECKS += [(p + 'pmap:0', 42, 1, n), (p + 'pmap:0', 40, 2, 32)]
    for k in range(4):
        CHECKS.append((p + 'pmap:0', 48 + 4 * k, 4, ('ne', 0) if k < n else 0))
    for k in range(n):
        CHECKS.append((p + 'st:%d' % k, 17, 18, b'*UDF Sparing Table'))
    # the set of places (locSparingTable lists them in block order, not in the order the tool made them)
    CHECKS.append((p + 'pmap:0', 42, 1, lambda i, n=n: n if placed(i, n) else 0xEE))
