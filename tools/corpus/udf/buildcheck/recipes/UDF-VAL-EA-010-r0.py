CASE = 'UDF-VAL-EA-010'; ROUTE = 0
# base built in HOST by the base case's driver steps (mounted on a local folder m): EDITS need HOST
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --media-type=hd --udfrev=0x0201 --blocksize=2048 img.img
mkdir m; mount -t udf -o loop img.img m
mknod m/node c 1 3
sync; umount m
'''
EDITS = [
    {'structure': 'extendedFileEntry of path /node (character device)', 'field': 'lengthExtendedAttr', 'offset': 208, 'size': 4, 'value': 48, 'at': 'path:/node'},
    {'structure': 'deviceSpec of path /node', 'field': 'attrLength', 'offset': 248, 'size': 4, 'value': 24, 'at': 'path:/node'},
    {'structure': 'deviceSpec of path /node', 'field': 'impUseLength', 'offset': 252, 'size': 4, 'value': 0, 'at': 'path:/node'},
    {'structure': 'extended attributes of path /node', 'field': 'former implementation use of the deviceSpec', 'offset': 264, 'size': 32, 'value': bytes.fromhex('0000000000000000000000000000000000000000000000000000000000000000'), 'at': 'path:/node'},
    {'structure': 'extendedFileEntry of path /node (character device)', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 248, 'at': 'path:/node'},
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
CHECKS = [('fe:/node', 0, 2, 266), ('fe:/node', 27, 1, 7), ('fe:/node', 208, 4, 48), ('fe:/node', 212, 4, 0),
          ('fe:/node', 10, 2, 248), ('fe:/node', 216, 2, 262),
          ('fe:/node', 232, 4, 0xFFFFFFFF), ('fe:/node', 236, 4, 0xFFFFFFFF),
          ('fe:/node', 240, 4, 12), ('fe:/node', 244, 1, 1), ('fe:/node', 248, 4, 24), ('fe:/node', 252, 4, 0),
          ('fe:/node', 256, 4, 1), ('fe:/node', 260, 4, 3), ('fe:/node', 264, 32, bytes(32))]
CHECKS += tagged('fe:/node') + tagged('fe:/node', 216)
