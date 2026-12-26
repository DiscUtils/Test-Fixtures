CASE = 'UDF-FSD-220'; ROUTE = 0
WRITER = ('udftools@1.0.0b3',)
HOST = '''
truncate -s 8388608 img.img
$MKUDFFS --blocksize=2048 img.img
'''
CHECKS = [('fsd', 28, 2, 2), ('fsd', 30, 2, 3)]
