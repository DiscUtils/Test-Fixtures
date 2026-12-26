CASE = 'UDF-SPARING-014'; ROUTE = 0
# one image per revision, 8 MiB (chosen)
HOST = '''
for v in 0150 0200 0201; do truncate -s 8M r$v.img; $MKUDFFS --spartable=2 --packetlen=32 --udfrev=0x$v r$v.img; done
'''
CHECKS = []
for v in ('0150', '0200', '0201'):
    p, n = 'r%s!' % v, int(v, 16)
    CHECKS += [(p + 'st:0', 40, 2, n), (p + 'st:1', 40, 2, n),     # sparing table identifier suffix
               (p + 'lvd', 240, 2, n), (p + 'pmap:0', 28, 2, n),   # the volume and the map carry the same revision
               (p + 'st:0', 48, 2, 32), (p + 'st:1', 48, 2, 32), (p + 'pmap:0', 44, 4, 312), (p + 'pmap:0', 40, 2, 32)]
