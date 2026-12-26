CASE = 'UDF-VAT-002'; ROUTE = 0
# the image file is not pre-created: mkudffs makes it, so that it ends where mkudffs last wrote
HOST = '$MKUDFFS --vat --udfrev=0x0201 img.img 4096'
CHECKS = [
    ('lvd', 268, 4, 2), ('pmap:0', 0, 1, 1), ('pmap:1', 0, 1, 2), ('pmap:1', 5, 22, b'*UDF Virtual Partition'),
    ('pmap:1', 28, 2, 0x0201),
    ('vatfe', 0, 2, 266), ('vatfe', 27, 1, 248), ('vatfe', 34, 2, ('mask', 7, 3)),   # EFE, VAT20, in-ICB
    ('vat', 0, 2, 152),                                   # lengthHeader
# NOT CHECKED the suffix variants 0x0200, 0x0250, 0x0260 (the route names 0x0201)
]
