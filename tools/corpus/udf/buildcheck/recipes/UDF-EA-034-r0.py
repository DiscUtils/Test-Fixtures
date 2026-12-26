CASE = 'UDF-EA-034'; ROUTE = 0
HOST = r'''
$MKUDFFS --new-file --vat --udfrev=0x0150 img.img 4096
cp img.img v2.img
'''
EDITS = [
    {'structure': 'impUseExtAttr in the extended attribute space of the VAT file entry (FE byte 200)', 'field': 'impIdent.ident', 'offset': 217, 'size': 23, 'value': bytes.fromhex('2a554446204f532f322045410000000000000000000000'), 'at': 'vat'},
    {'structure': 'LVExtensionEA (implementation use of the same EA, FE byte 248)', 'field': 'headerChecksum', 'offset': 248, 'size': 2, 'value': 0x48B, 'at': 'vat'},
    {'structure': 'impUseExtAttr in the extended attribute space of the VAT file entry (FE byte 200)', 'field': 'impIdent.ident', 'offset': 217, 'size': 23, 'value': bytes.fromhex('2a554446204f532f322045414c656e6774680000000000'), 'at': 'vat', 'image': 'v2'},
    {'structure': 'LVExtensionEA (implementation use of the same EA, FE byte 248)', 'field': 'headerChecksum', 'offset': 248, 'size': 2, 'value': 0x6ED, 'at': 'vat', 'image': 'v2'},
]
CHECKSUM = 'recompute'

def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def tagged(loc, base=0, img=''):
    """tag checksum and CRC of the descriptor at byte `base` of the locator's structure are right"""
    def sub(i):
        return i.get(loc)[base:]
    return [(img + loc, base + 8, 2, lambda i: crc(sub(i)[16:16 + int.from_bytes(sub(i)[10:12], 'little')])),
            (img + loc, base + 4, 1, lambda i: (sum(sub(i)[:4]) + sum(sub(i)[5:16])) & 0xFF)]
def le(b, o, n):
    return int.from_bytes(b[o:o + n], 'little')
CHECKS = []
CHECKS += [('vatfe', 0, 2, 261), ('vatfe', 27, 1, 0), ('vatfe', 168, 4, 220),
           ('vatfe', 176, 2, 262), ('vatfe', 192, 4, 24), ('vatfe', 196, 4, 220),
           ('vatfe', 200, 4, 2048), ('vatfe', 176, 4, 131334),
           ('vatfe', 0, 2, lambda i: 261 if len(i.d) // i.bs < 131334 else 0)]
CHECKS += tagged('vatfe', 0, '')
CHECKS += [('vatfe', 208, 4, 196), ('vatfe', 212, 4, 146), ('vatfe', 216, 1, 0),
           ('vatfe', 217, 23, b'*UDF OS/2 EA\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00'), ('vatfe', 248, 2, 0x048B),
           ('vatfe', 248, 2, lambda i: sum(i.get('vatfe')[200:248]) & 0xFFFF)]
CHECKS += [('v2!vatfe', 0, 2, 261), ('v2!vatfe', 27, 1, 0), ('v2!vatfe', 168, 4, 220),
           ('v2!vatfe', 176, 2, 262), ('v2!vatfe', 192, 4, 24), ('v2!vatfe', 196, 4, 220),
           ('v2!vatfe', 200, 4, 2048), ('v2!vatfe', 176, 4, 131334),
           ('v2!vatfe', 0, 2, lambda i: 261 if len(i.d) // i.bs < 131334 else 0)]
CHECKS += tagged('vatfe', 0, 'v2!')
CHECKS += [('v2!vatfe', 208, 4, 196), ('v2!vatfe', 212, 4, 146), ('v2!vatfe', 216, 1, 0),
           ('v2!vatfe', 217, 23, b'*UDF OS/2 EALength\x00\x00\x00\x00\x00'), ('v2!vatfe', 248, 2, 0x06ED),
           ('v2!vatfe', 248, 2, lambda i: sum(i.get('vatfe')[200:248]) & 0xFFFF)]
