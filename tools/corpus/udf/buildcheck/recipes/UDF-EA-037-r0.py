CASE = 'UDF-EA-037'; ROUTE = 0
HOST = r'''
$MKUDFFS --new-file --vat --udfrev=0x0150 img.img 4096
'''
EDITS = [
    {'structure': 'impUseExtAttr in the extended attribute space of the VAT file entry (FE byte 200)', 'field': 'attrLength', 'offset': 208, 'size': 4, 'value': 48, 'at': 'vat'},
    {'structure': 'impUseExtAttr in the extended attribute space of the VAT file entry (FE byte 200)', 'field': 'impUseLength', 'offset': 212, 'size': 4, 'value': 0, 'at': 'vat'},
    {'structure': 'impUseExtAttr in the extended attribute space of the VAT file entry (FE byte 200)', 'field': 'impIdent.ident', 'offset': 217, 'size': 23, 'value': bytes.fromhex('0000000000000000000000000000000000000000000000'), 'at': 'vat'},
    {'structure': 'impUseExtAttr FreeEASpace at EA-space offset 72 (FE byte 248) of the VAT file entry', 'field': 'attrType', 'offset': 248, 'size': 4, 'value': 0x800, 'at': 'vat'},
    {'structure': 'impUseExtAttr FreeEASpace at EA-space offset 72 (FE byte 248) of the VAT file entry', 'field': 'attrSubtype', 'offset': 252, 'size': 1, 'value': 1, 'at': 'vat'},
    {'structure': 'impUseExtAttr FreeEASpace at EA-space offset 72 (FE byte 248) of the VAT file entry', 'field': 'reserved', 'offset': 253, 'size': 3, 'value': bytes.fromhex('000000'), 'at': 'vat'},
    {'structure': 'impUseExtAttr FreeEASpace at EA-space offset 72 (FE byte 248) of the VAT file entry', 'field': 'attrLength', 'offset': 256, 'size': 4, 'value': 148, 'at': 'vat'},
    {'structure': 'impUseExtAttr FreeEASpace at EA-space offset 72 (FE byte 248) of the VAT file entry', 'field': 'impUseLength', 'offset': 260, 'size': 4, 'value': 100, 'at': 'vat'},
    {'structure': 'impUseExtAttr FreeEASpace at EA-space offset 72 (FE byte 248) of the VAT file entry', 'field': 'impIdent', 'offset': 264, 'size': 32, 'value': bytes.fromhex('002a554446204672656545415370616365000000000000005001000000000000'), 'at': 'vat'},
    {'structure': 'freeEaSpace (attribute offset 48)', 'field': 'headerChecksum', 'offset': 296, 'size': 2, 'value': bytes.fromhex('6f06'), 'at': 'vat'},
    {'structure': 'extended attributes of the VAT file entry', 'field': 'free bytes of the FreeEASpace attribute', 'offset': 298, 'size': 98, 'value': bytes.fromhex('0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000'), 'at': 'vat'},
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
CHECKS += [('vatfe', 208, 4, 48), ('vatfe', 212, 4, 0), ('vatfe', 216, 1, 0), ('vatfe', 217, 23, bytes(23)),
           ('vatfe', 248, 4, 2048), ('vatfe', 252, 1, 1), ('vatfe', 253, 3, bytes(3)), ('vatfe', 256, 4, 148),
           ('vatfe', 260, 4, 100), ('vatfe', 264, 32, bytes.fromhex('002a554446204672656545415370616365000000000000005001000000000000')), ('vatfe', 296, 2, 0x066F),
           ('vatfe', 296, 2, lambda i: sum(i.get('vatfe')[248:296]) & 0xFFFF), ('vatfe', 298, 98, bytes(98)),
           ('vatfe', 256, 4, lambda i: le(i.get('vatfe'), 168, 4) - 24 - 48)]     # the chain ends at L_EA
