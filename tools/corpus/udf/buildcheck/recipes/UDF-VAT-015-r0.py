CASE = 'UDF-VAT-015'; ROUTE = 0
# the image file is not pre-created: mkudffs makes it, so that it ends where mkudffs last wrote
HOST = '$MKUDFFS --vat img.img 4096'
CHECKS = [
    ('lvd', 268, 4, 2), ('pmap:0', 0, 1, 1), ('pmap:1', 0, 1, 2), ('pmap:1', 5, 22, b'*UDF Virtual Partition'),
    ('pd', 56, 4, 0), ('pd', 64, 4, 0),
    ('vatfe', 0, 16, lambda i: i.block(i.nblocks - 1)[:16]),
    ('vatfe', 34, 2, ('mask', 7, 3)),
# NOT CHECKED the -EACCES of a read-write mount: reader behaviour, not in the bytes
]
