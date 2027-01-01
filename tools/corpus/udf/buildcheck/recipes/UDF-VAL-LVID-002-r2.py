CASE = 'UDF-VAL-LVID-002'; ROUTE = 2
HOST = '$MKUDFFS --media-type=cdr --vat --new-file img.img 4096'
CHECKS = [
    ('lvid', 28, 4, 0),                           # open
    ('lvd', 268, 4, 2),
    ('pmap:1', 5, 22, b'*UDF Virtual Partition'),
]
