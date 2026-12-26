CASE = 'UDF-VAT-033'; ROUTE = 0
# the image file is not pre-created: mkudffs makes it, so that it ends where mkudffs last wrote
HOST = '$MKUDFFS --vat img.img 4096'
CHECKS = [
    ('lvd', 268, 4, 2), ('pmap:0', 0, 1, 1), ('pmap:1', 0, 1, 2), ('pmap:1', 5, 22, b'*UDF Virtual Partition'),
    ('pmap:0', 4, 2, 0), ('pmap:1', 38, 2, 0), ('pd', 22, 2, 0),   # both maps name partition 0
    ('lvd', 484, 2, 0),
    ('lvd', 256, 2, 1), ('fsd', 408, 2, 1),               # FSD and root through the virtual map
    ('fe:/', 0, 2, 266),
]
