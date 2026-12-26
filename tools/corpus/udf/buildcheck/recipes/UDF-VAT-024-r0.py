CASE = 'UDF-VAT-024'; ROUTE = 0
# the image file is not pre-created: mkudffs makes it, so that it ends where mkudffs last wrote
HOST = '$MKUDFFS --vat --udfrev=0x0200 img.img 4096'
CHECKS = [
    ('lvd', 268, 4, 2), ('pmap:0', 0, 1, 1), ('pmap:1', 0, 1, 2), ('pmap:1', 5, 22, b'*UDF Virtual Partition'),
    ('vatfe', 27, 1, 248), ('vatfe', 34, 2, ('mask', 7, 3)), ('vat', 0, 2, 152),
    ('vatfe', 208, 4, 0),
    ('vatfe', 212, 4, lambda i: i.vatfe()[56:60]),
    ('vatfe', 56, 8, lambda i: min(int.from_bytes(i.vatfe()[56:64], 'little'), i.bs)),   # at most one block
# NOT CHECKED the short-AD extent variants (field-edit routes)
]
