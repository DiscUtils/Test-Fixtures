CASE = 'UDF-VAL-PMAP-003'; ROUTE = 1
# 4096 blocks chosen (2048 bytes each)
HOST = '$MKUDFFS --media-type=dvd --new-file img.img 4096'
CHECKS = [
    ('pd', 184, 4, 1),                 # accessType read-only
    ('lvd', 212, 4, 2048),
    ('pmap:0', 0, 1, 1),               # excludes a sparable map
]
