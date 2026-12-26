CASE = 'UDF-FSD-010'; ROUTE = 0
# <rev> of the route: the old revision 1.02, and 2.01
HOST = '''
truncate -s 4M a.img; $MKUDFFS --udfrev=0x0102 a.img
truncate -s 4M b.img; $MKUDFFS --udfrev=0x0201 b.img
'''
CHECKS = []
for i, rev in (('a', 0x0102), ('b', 0x0201)):
    CHECKS += [(i + '!fsd', 417, 19, b'*OSTA UDF Compliant'), (i + '!fsd', 440, 2, rev)]
