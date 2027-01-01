CASE = 'UDF-VAL-REVISION-004'; ROUTE = 0
WRITER = ('udftools@1.0.0b3',)
HOST = '''
truncate -s 8388608 img.img
$MKUDFFS --blocksize=2048 --media-type=cdrw --udfrev=0x0102 img.img
'''
CHECKS = [
    ('lvd', 240, 2, 0x0102),
    ('pmap:0', 0, 1, 2),
    ('pmap:0', 5, 23, b'*UDF Sparable Partition'),
    ('pmap:0', 28, 2, 0x0102),
    ('pmap:0', 40, 2, 32),
    ('st:0', 17, 18, b'*UDF Sparing Table'),
]
