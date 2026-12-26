CASE = 'UDF-FE-220'; ROUTE = 0
WRITER = ('udftools@1.0.0b3',)
HOST = '''
truncate -s 8388608 img.img
$MKUDFFS --blocksize=2048 img.img
'''
CHECKS = [
    ('fe:/', 0, 2, 266),                           # default revision 2.01: root is an Extended File Entry
    ('fe:/', 128, 4, 0),                           # checkpoint
]
