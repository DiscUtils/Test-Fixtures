CASE = 'UDF-EFE-016'; ROUTE = 0
HOST = r'''
$MKUDFFS --new-file img.img 4096
'''
EDITS = [
    {'structure': 'extendedFileEntry of path /', 'field': 'createTime', 'offset': 104, 'size': 12, 'value': bytes.fromhex('0010e8070101000000000000'), 'at': 'path:/'},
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
CHECKS = [('fe:/', 0, 2, 266), ('lvidiu', 40, 2, 0x0201), ('fe:/', 104, 12, bytes.fromhex('0010e8070101000000000000'))]
for o in (80, 92, 116):                 # access, modification and attribute times differ from createTime
    CHECKS.append(('fe:/', o, 12, lambda i, o=o: i.get('fe:/')[o:o + 12] if i.get('fe:/')[o:o + 12] != i.get('fe:/')[104:116] else bytes(12)))
CHECKS += tagged('fe:/')
