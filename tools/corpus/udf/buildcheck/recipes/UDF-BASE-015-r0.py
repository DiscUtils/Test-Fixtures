CASE = 'UDF-BASE-015'; ROUTE = 0
HOST = '$MKUDFFS --media-type=hd --new-file img.img 8192'
CHECKS = [
    ('lvd', 440, 6, bytes([1, 6, 1, 0, 0, 0])),
    ('lvd', 264, 4, 6),
    ('lvd', 268, 4, 1),
    ('lvd', 212, 4, 512),
    ('lvd', 240, 2, 0x0201),
    ('pd', 184, 4, 4),
    ('pd', 64, 4, ('ne', 0)),                     # unallocated space bitmap
    ('sbd', 0, 2, 264),
]
