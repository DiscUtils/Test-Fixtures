CASE = 'UDF-SPARING-013'; ROUTE = 0
# one image per block size, 8192 blocks each (chosen), sparse
HOST = '''
for b in 512 1024 2048 4096; do truncate -s $((b * 8192)) b$b.img; $MKUDFFS --blocksize=$b --spartable=2 --packetlen=32 --sparspace=1024 --udfrev=0x0201 b$b.img; done
'''
CHECKS = []

def mapped(img, t, n, step):
    return lambda i: int.from_bytes(i.sparing_table(t)[60:64], 'little') + step * n
def unused(name, tables, entries, step):
    for t in range(tables):
        for n in range(entries):
            CHECKS.append((name + 'st:%d' % t, 56 + 8 * n, 4, 0xFFFFFFFF))
            if n:
                CHECKS.append((name + 'st:%d' % t, 60 + 8 * n, 4, mapped(name, t, n, step)))

for b in (512, 1024, 2048, 4096):
    p = 'b%d!' % b
    CHECKS += [(p + 'lvd', 212, 4, b), (p + 'pmap:0', 40, 2, 32), (p + 'pmap:0', 42, 1, 2), (p + 'pmap:0', 44, 4, 312),
               (p + 'st:0', 48, 2, 32), (p + 'st:1', 48, 2, 32)]
    unused(p, 2, 32, 32)
