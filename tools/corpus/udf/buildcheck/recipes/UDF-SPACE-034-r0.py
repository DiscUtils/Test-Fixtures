CASE = 'UDF-SPACE-034'; ROUTE = 0
# 2048 blocks of 2048 bytes (choice): mkudffs 2.3 refuses worm at 3072 blocks and more ("Not enough blocks on device")
HOST = 'truncate -s 4M img.img; $MKUDFFS --media-type=worm --space=unallocbitmap img.img'
CHECKS = [
    ('pd', 184, 4, 2),                 # write-once
    ('pd', 64, 4, ('ne', 0)), ('pd', 56, 4, 0),
    ('sbd', 0, 2, 264),
    ('lvd', 268, 4, 1), ('pmap:0', 0, 1, 1),   # no VAT
    ('fe:/', 20, 2, 4096),             # ICB strategy 4096
    ('pd', 25, 6, b'+NSR03'),
]
