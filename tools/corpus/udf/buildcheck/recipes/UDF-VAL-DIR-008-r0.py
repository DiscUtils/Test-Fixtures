CASE = 'UDF-VAL-DIR-008'; ROUTE = 0
HOST = 'truncate -s 4M img.img; $MKUDFFS --ad=inicb img.img'
CHECKS = [
    ('fe:/', 0, 2, 266),
    ('fe:/', 34, 2, ('mask', 7, 3)),
    ('fe:/', 212, 4, 40),                  # lengthAllocDescs: the parent FID, after the EA area
    ('fe:/', 56, 8, 40),
    ('data:/', 0, 2, 257),                 # FID tag inside the file entry
    ('fid:/', 18, 1, 0x0A),
]
