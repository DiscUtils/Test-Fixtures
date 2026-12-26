CASE = 'UDF-VAT-006'; ROUTE = 0
# the image file is not pre-created: mkudffs makes it, so that it ends where mkudffs last wrote
HOST = '$MKUDFFS --vat --udfrev=0x0201 img.img 4096'
CHECKS = [
    ('lvd', 268, 4, 2), ('pmap:0', 0, 1, 1), ('pmap:1', 0, 1, 2), ('pmap:1', 5, 22, b'*UDF Virtual Partition'),
    ('vatfe', 0, 2, 266), ('vatfe', 27, 1, 248), ('vatfe', 34, 2, ('mask', 7, 3)),   # EFE, VAT20, in-ICB
    ('vat', 0, 2, 152),                                   # lengthHeader
    ('vatfe', 208, 4, 0),                                 # no extended attributes
    ('vatfe', 212, 4, lambda i: i.vatfe()[56:60]),        # in-ICB length = informationLength
    ('vatfe', 216, 2, 152),                               # header at the start of the in-ICB data
]
