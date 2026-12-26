CASE = 'UDF-EA-027'; ROUTE = 0
# base built in HOST by the base case's driver steps (mounted on a local folder m): EDITS need HOST
# the block-device variant (file type 6, base UDF-EA-025) is not built: the route is the character device
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --media-type=hd --udfrev=0x0201 --blocksize=2048 img.img
mkdir m; mount -t udf -o loop img.img m
mknod m/node c 1 3
sync; umount m
'''
EDITS = [
    {'structure': 'extendedFileEntry of path /node (character device)', 'field': 'lengthExtendedAttr', 'offset': 208, 'size': 4, 'value': 0, 'at': 'path:/node'},
    {'structure': 'extendedFileEntry of path /node (character device)', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 200, 'at': 'path:/node'},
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
CHECKS = [('fe:/node', 0, 2, 266), ('fe:/node', 27, 1, 7), ('fe:/node', 208, 4, 0), ('fe:/node', 212, 4, 0),
          ('fe:/node', 10, 2, 200),
          ('fe:/node', 240, 4, 12), ('fe:/node', 256, 4, 1)]      # the attribute bytes stay, outside L_EA
CHECKS += tagged('fe:/node')
