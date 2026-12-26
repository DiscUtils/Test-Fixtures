CASE = 'UDF-SPACE-029'; ROUTE = 0
# both listed revisions, 4096 blocks each
HOST = '''
$MKUDFFS --media-type=cdr --vat --udfrev=0x0200 --new-file img.img 4096
$MKUDFFS --media-type=cdr --vat --udfrev=0x0250 --new-file b.img 4096
'''
CHECKS = []
for p, rev in (('', 0x0200), ('b!', 0x0250)):
    CHECKS += [
        (p + 'pd', 56, 40, bytes(40)),     # no space table or bitmap
        (p + 'pmap:1', 5, 22, b'*UDF Virtual Partition'),
        (p + 'lvd', 240, 2, rev),
        (p + 'vatfe', 27, 1, 248),
    ]
# NOT CHECKED statfs f_bfree 0 (driver behaviour)
