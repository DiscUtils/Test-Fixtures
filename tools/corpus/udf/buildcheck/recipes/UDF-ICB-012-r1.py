CASE = 'UDF-ICB-012'; ROUTE = 1
HOST = 'truncate -s 16M img.img; $MKUDFFS --media-type=cdrw --udfrev=0x0150 img.img'
CHECKS = [
    ('fe:/', 0, 2, 261),                          # no EFE at 1.50
    ('fid:/Non-Allocatable Space', 18, 1, ('mask', 1, 1)),   # hidden
    ('fe:/Non-Allocatable Space', 0, 2, 261),
    ('fe:/Non-Allocatable Space', 34, 2, ('mask', 0x3E38, 0x0400)),   # system bit only of the listed bits
    ('fe:/Non-Allocatable Space', 34, 2, ('mask', 7, 0)),    # short_ad
]
