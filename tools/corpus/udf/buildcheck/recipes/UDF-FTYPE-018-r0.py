CASE = 'UDF-FTYPE-018'; ROUTE = 0
HOST = 'truncate -s 4M img.img; $MKUDFFS --ad=inicb img.img'
CHECKS = [
    ('fe:/', 27, 1, 4),
    ('fe:/', 34, 2, ('mask', 7, 3)),
    ('fe:/', 56, 8, lambda i: int.from_bytes(i.get('fe:/')[212:216], 'little')),   # informationLength = L_AD
    ('data:/', 0, 2, 257),
]
