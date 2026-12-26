CASE = 'UDF-SPACE-004'; ROUTE = 0
HOST = '$MKUDFFS --media-type=cdr --vat --udfrev=0x0201 --new-file img.img 4096'
CHECKS = [
    ('pd', 56, 40, bytes(40)),         # partition header all zero
    ('pd', 184, 4, 2),                 # write-once
    ('pmap:1', 5, 22, b'*UDF Virtual Partition'),
    ('vatfe', 27, 1, 248),             # 2.00 style VAT
    ('lvd', 240, 2, 0x0201),
]
