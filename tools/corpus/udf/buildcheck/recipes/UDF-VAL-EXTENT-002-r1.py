CASE = 'UDF-VAL-EXTENT-002'; ROUTE = 1
HOST = 'truncate -s 4M img.img; $MKUDFFS --ad=long img.img'
CHECKS = [
    ('fe:/', 34, 2, ('mask', 7, 1)),       # long_ad
    ('nads:/', 0, 4, ('ne', 0)),
    ('ad:/:0', 8, 2, 0),                   # explicit partition reference
]
