CASE = 'UDF-VAL-SPARING-007'; ROUTE = 1
# 8 MiB (chosen)
HOST = 'truncate -s 8M img.img; $MKUDFFS --spartable=2 --packetlen=32 --sparspace=16 --udfrev=0x0201 img.img'
CHECKS = [
    ('pmap:0', 40, 2, 32), ('pmap:0', 42, 1, 2), ('pmap:0', 44, 4, 56),
    ('st:0', 48, 2, 0), ('st:1', 48, 2, 0),
]
