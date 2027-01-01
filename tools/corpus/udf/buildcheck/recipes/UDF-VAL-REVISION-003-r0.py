CASE = 'UDF-VAL-REVISION-003'; ROUTE = 0
WRITER = ('udftools@1.0.0b3',)
HOST = '''
truncate -s 8388608 img.img
$MKUDFFS --blocksize=2048 --media-type=cdr --udfrev=0x0102 img.img 4096
'''
CHECKS = [
    ('lvd', 240, 2, 0x0102),                       # volume revision
    ('pmap:1', 0, 1, 2),
    ('pmap:1', 5, 22, b'*UDF Virtual Partition'),
    ('pmap:1', 28, 2, 0x0102),
    ('vatfe', 27, 1, 0),                           # 1.50 VAT form (file type 0, trailer)
    ('vat', -35, 22, b'*UDF Virtual Alloc Tbl'),
    ('vat', -12, 2, 0x0102),
]
