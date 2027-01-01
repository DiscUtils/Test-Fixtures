CASE = 'UDF-VAL-SPACE-003'; ROUTE = 0
# variants 0x0200 and 0x0201 (this route); one image each, 8 MiB (chosen)
HOST = '''
for v in 0200 0201; do truncate -s 8M r$v.img; $MKUDFFS --udfrev=0x$v r$v.img; done
'''
CHECKS = []
for v in ('0200', '0201'):
    n = int(v, 16)
    CHECKS += [
        ('r%s!lvid' % v, 72, 4, 1),            # one partition: implementation use at 88
        ('r%s!lvid' % v, 128, 2, n), ('r%s!lvid' % v, 130, 2, n), ('r%s!lvid' % v, 132, 2, n),
    ]
