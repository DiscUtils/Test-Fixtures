CASE = 'UDF-EA-038'; ROUTE = 0
# 4096 blocks (record: smaller than 131334 blocks)
HOST = '$MKUDFFS --new-file --vat --udfrev=0x0150 img.img 4096'

CHECKS = [
    ('vatfe', 0, 2, 261), ('vatfe', 27, 1, 0),                       # FE, file type VAT15
    ('vatfe', 34, 2, ('mask', 7, 3)),                                # in-ICB
    ('vatfe', 168, 4, 220),                                          # L_EA = 24 + 196
    ('vatfe', 176, 2, 262), ('vatfe', 176, 4, 131334),               # EA header tag read as VAT entry 0
    ('vatfe', 192, 4, 24), ('vatfe', 196, 4, 220),                   # impAttrLocation, appAttrLocation
    ('vatfe', 200, 4, 2048),                                         # implementation use EA
    ('vatfe', 208, 4, 196), ('vatfe', 212, 4, 146),                  # attrLength, impUseLength
    ('vatfe', 217, 20, b'*UDF VAT LVExtension'),
    ('vatfe', 240, 2, 0x0150), ('vatfe', 242, 1, 4), ('vatfe', 243, 1, 5),   # UDF revision, OS class UNIX, OS id Linux
    ('vatfe', 0, 2, lambda i: 261 if len(i.d) // i.bs < 131334 else 0),
]
