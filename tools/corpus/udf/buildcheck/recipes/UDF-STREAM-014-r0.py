CASE = 'UDF-STREAM-014'; ROUTE = 0
# 8192 blocks (chosen)
HOST = '$MKUDFFS --new-file --udfrev=0x0150 img.img 8192'
CHECKS = [
    ('lvd', 240, 2, 0x0150),
    ('fe:/', 0, 2, 261),       # plain file entry
]
# NOT CHECKED extendedAttrICB position at FE offset 112 (a fixed layout, the record states no value)
