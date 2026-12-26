CASE = 'UDF-SPARING-030'; ROUTE = 0
# 8 MiB (chosen)
HOST = 'truncate -s 8M img.img; $MKUDFFS --spartable=2 --packetlen=32 --udfrev=0x0201 img.img'
CHECKS = [
    ('pmap:0', 0, 1, 2), ('pmap:0', 5, 23, b'*UDF Sparable Partition'),
    ('pmap:0', 38, 2, 0), ('pd', 22, 2, 0),               # map and descriptor partition number 0
    ('pmap:0', 40, 2, 32), ('pmap:0', 44, 4, 312),
]
