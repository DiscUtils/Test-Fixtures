CASE = 'UDF-VAT-009'; ROUTE = 1
# the image file is not pre-created: mkudffs makes it, so that it ends where mkudffs last wrote

HOST = '$MKUDFFS --vat img.img 4096'
def ent(i, n):
    return int.from_bytes(i.vatentries()[4 * n:4 * n + 4], 'little')
CHECKS = [
    ('lvd', 268, 4, 2), ('pmap:0', 0, 1, 1), ('pmap:1', 0, 1, 2), ('pmap:1', 5, 22, b'*UDF Virtual Partition'),
    ('pmap:1', 28, 2, 0x0201), ('vatfe', 208, 4, 0),
    ('vatfe', 56, 8, 152 + 8),                            # FSD and root entries only
    ('avdp', 12, 4, lambda i: 256 if ent(i, 0) != ent(i, 1) else 0),   # two different places
    ('fsd', 0, 2, 256), ('fe:/', 0, 2, 266),              # found at partition start + entry
]
# NOT CHECKED entries for several files and directories: mkudffs writes none (the makefs route)
