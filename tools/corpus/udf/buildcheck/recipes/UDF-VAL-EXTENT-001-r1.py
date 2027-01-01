CASE = 'UDF-VAL-EXTENT-001'; ROUTE = 1
HOST = 'truncate -s 4M img.img; $MKUDFFS --ad=short img.img'
CHECKS = [
    ('fe:/', 34, 2, ('mask', 7, 0)),       # short_ad
    ('nads:/', 0, 4, ('ne', 0)),           # the root holds at least one short_ad
]
