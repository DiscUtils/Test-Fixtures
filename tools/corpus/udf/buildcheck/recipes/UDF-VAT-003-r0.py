CASE = 'UDF-VAT-003'; ROUTE = 0
HOST = '$MKUDFFS --vat --udfrev=0x0150 --new-file img.img 4096'
CHECKS = [
    ('vatfe', 27, 1, 0),                                  # file type VAT15 (0)
    ('vatfe', 34, 2, ('mask', 7, 3)),                     # in-ICB
    ('vatfe', 168, 4, 220),                               # L_EA 220
    ('vat', -36 + 1, 22, b'*UDF Virtual Alloc Tbl'),      # 36-byte trailer: regid, previousVATICBLoc
    ('vatfe', 56, 8, lambda i: len(i.vatentries()) // 4 * 4 + 36),   # informationLength = 4 n + 36
]
