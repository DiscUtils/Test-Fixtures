CASE = 'UDF-SPARING-028'; ROUTE = 0
# <N> of the route is chosen as 2; image 64 MiB (the route's choice)
HOST = 'truncate -s 64M img.img; $MKUDFFS --spartable=2 --packetlen=32 --sparspace=1024 --udfrev=0x0201 img.img'
CHECKS = [
    ('pmap:0', 0, 1, 2), ('pmap:0', 5, 23, b'*UDF Sparable Partition'), ('pmap:0', 40, 2, 32), ('pmap:0', 42, 1, 2),
    ('pmap:0', 56, 8, 0),                                 # unused locSparingTable slots stay 0
    ('st:0', 48, 2, 32), ('st:1', 48, 2, 32),             # reallocationTableLen 1024/32
]
# every entry: origLocation 0xFFFFFFFF, mappedLocation = sspace start + i*32
def mapped(t, n):
    return lambda i: int.from_bytes(i.sparing_table(t)[60:64], 'little') + 32 * n
for t in (0, 1):
    for n in range(32):
        CHECKS.append(('st:%d' % t, 56 + 8 * n, 4, 0xFFFFFFFF))
        if n:
            CHECKS.append(('st:%d' % t, 60 + 8 * n, 4, mapped(t, n)))
