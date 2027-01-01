CASE = 'UDF-VAL-VAT-008'; ROUTE = 0
# the image file is not pre-created: mkudffs makes it, so that it ends where mkudffs last wrote
HOST = '$MKUDFFS --vat --udfrev=0x0150 img.img 4096'
CHECKS = [
    ('lvd', 268, 4, 2), ('pmap:0', 0, 1, 1), ('pmap:1', 0, 1, 2), ('pmap:1', 5, 22, b'*UDF Virtual Partition'),
    ('vatfe', 0, 2, 261), ('vatfe', 27, 1, 0), ('vatfe', 34, 2, ('mask', 7, 3)),
    ('vatfe', 168, 4, 220),                               # L_EA; VAT data at FE offset 396
    ('vatfe', 217, 20, b'*UDF VAT LVExtension'),
    ('vatfe', 250, 8, lambda i: i.vatfe()[160:168]),      # verificationID = uniqueID
    ('vatfe', 258, 4, lambda i: i.lvidiu()[32:36]), ('vatfe', 262, 4, lambda i: i.lvidiu()[36:40]),
    ('vatfe', 172, 4, lambda i: i.vatfe()[56:60]),        # all data in the ICB
    ('vatfe', 56, 8, lambda i: len(i.vatentries()) // 4 * 4 + 36),
    ('vat', -36 + 1, 22, b'*UDF Virtual Alloc Tbl'),
    ('vatfe', 176, 4, 0x00020106),                        # what Linux takes for virtual block 0
    ('avdp', 12, 4, lambda i: 256 if i.nblocks <= 0x00020106 else 0),   # and it is outside the volume
]
