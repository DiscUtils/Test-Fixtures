CASE = 'UDF-LVID-005'; ROUTE = 1
# NOT CHECKED freeSpaceTable[1] (the record leaves it unobserved)
HOST = '$MKUDFFS --vat --new-file img.img 4096'
CHECKS = [
    ('lvid', 72, 4, 2),
    ('lvd', 268, 4, 2),
    ('lvid', 92, 4, 0xFFFFFFFF),                   # sizeTable[1]
    ('lvid', 132, 4, 1), ('lvid', 136, 2, 0x0201),  # impl use at 96: its numDirs (36) and minUDFReadRev (40)
]
