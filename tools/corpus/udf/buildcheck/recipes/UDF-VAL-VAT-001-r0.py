CASE = 'UDF-VAL-VAT-001'; ROUTE = 0
# the image file is not pre-created: mkudffs makes it, so that it ends where mkudffs last wrote
HOST = '$MKUDFFS --vat --udfrev=0x0201 img.img 4096'
CHECKS = [
    ('lvd', 268, 4, 2), ('pmap:0', 0, 1, 1), ('pmap:1', 0, 1, 2), ('pmap:1', 5, 22, b'*UDF Virtual Partition'),
    ('vatfe', 0, 2, 266), ('vatfe', 27, 1, 248), ('vatfe', 34, 2, ('mask', 7, 3)),   # EFE, VAT20, in-ICB
    ('vat', 0, 2, 152),                                   # lengthHeader
    ('vat', 2, 2, 0),                                     # lengthImpUse
    ('vat', 4, 128, lambda i: i.get('lvd')[84:212]),      # logicalVolIdent
    ('vat', 132, 4, 0xFFFFFFFF),                          # previousVATICBLoc
    ('vat', 136, 4, lambda i: i.lvidiu()[32:36]), ('vat', 140, 4, lambda i: i.lvidiu()[36:40]),
    ('vat', 144, 2, lambda i: i.lvidiu()[40:42]), ('vat', 146, 2, lambda i: i.lvidiu()[42:44]),
    ('vat', 148, 2, lambda i: i.lvidiu()[44:46]),
    ('vatfe', 56, 8, lambda i: 152 + len(i.vatentries()) // 4 * 4),   # entries = (size - 152) / 4
    ('fe:/', 0, 2, 266),                                  # reads through the VAT
    ('avdp', 12, 4, lambda i: 256 if [n for o, n, x in i.fids(*i.lookup('/'))] == [''] else 0),   # no FID for the VAT
]
