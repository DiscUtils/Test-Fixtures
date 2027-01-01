CASE = 'UDF-VAL-SPACE-003'; ROUTE = 1
# variants 0x0250 and 0x0260 (this route); one image each, 4096 blocks (the VAT must be in the last block)
HOST = '''
for v in 0250 0260; do $MKUDFFS --vat --udfrev=0x$v --new-file r$v.img 4096; done
'''
CHECKS = []
for v in ('0250', '0260'):
    n = int(v, 16)
    CHECKS += [
        ('r%s!lvid' % v, 72, 4, 2),            # two partitions: implementation use at 96
        ('r%s!lvid' % v, 136, 2, 0x0250), ('r%s!lvid' % v, 138, 2, n), ('r%s!lvid' % v, 140, 2, n),
    ]
