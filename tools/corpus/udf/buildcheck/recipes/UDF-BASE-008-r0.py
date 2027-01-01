CASE = 'UDF-BASE-008'; ROUTE = 0
# blocksize 2048, 4096 blocks (choices)
HOST = '$MKUDFFS --new-file --blocksize=2048 --media-type=cdr --udfrev=0x0150 img.img 4096'
def u(b, o, n):
    return int.from_bytes(b[o:o + n], 'little')
CHECKS = [
    ('vatfe', 0, 2, 261), ('vatfe', 27, 1, 0), ('vatfe', 34, 2, ('mask', 7, 3)),
    ('vatfe', 168, 4, 220),
    ('vatfe', 192, 4, 24), ('vatfe', 196, 4, 220),
    ('vatfe', 200, 4, 2048),
    ('vatfe', 208, 4, 196), ('vatfe', 212, 4, 146),
    ('vatfe', 217, 20, b'*UDF VAT LVExtension'),
    ('vatfe', 248, 2, lambda i: sum(i.vatfe()[200:248]) & 0xFFFF),               # headerChecksum
    ('vatfe', 250, 8, lambda i: u(i.vatfe(), 160, 8)),                           # verificationID = uniqueID
    ('vatfe', 258, 4, lambda i: u(i.lvidiu(), 32, 4)),                           # numFiles
    ('vatfe', 262, 4, lambda i: u(i.lvidiu(), 36, 4)),                           # numDirs
    ('vatfe', 266, 128, lambda i: i.get('lvd')[84:212]),                         # logicalVolIdent
    ('vat', -35, 22, b'*UDF Virtual Alloc Tbl'),                                 # 36-byte VAT15 trailer
    ('vatfe', 56, 8, lambda i: len(i.vatentries()) // 4 * 4 + 36),
    ('vatfe', 176, 4, 131334),
    ('vatfe', 0, 2, lambda i: 261 if len(i.d) // i.bs < 131334 else 0),
]
