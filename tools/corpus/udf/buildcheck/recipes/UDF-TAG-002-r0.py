CASE = 'UDF-TAG-002'; ROUTE = 0
# 16 MiB (chosen)
HOST = 'truncate -s 16M img.img; $MKUDFFS --media-type=dvdrw img.img'
def u(b, o, n):
    return int.from_bytes(b[o:o + n], 'little')
CHECKS = [
    ('pmap:0', 5, 23, b'*UDF Sparable Partition'), ('pmap:0', 42, 1, 2),
    ('pd', 68, 4, 0),                                          # space bitmap at partition block 0
    ('pd', 188, 4, ('ne', 0)),                                 # so physical differs from logical
    ('sbd', 12, 4, 0),
    ('fsd', 12, 4, lambda i: u(i.vds(6), 252, 4)),             # FSD tagLocation = its logical block
    ('fe:/', 12, 4, lambda i: u(i.fsd(), 404, 4)),             # root entry tagLocation = its logical block
]
