CASE = 'UDF-FE-006'; ROUTE = 0
# base built in HOST by the base case's driver steps (mounted on a local folder m): EDITS need HOST
# img: smaller (0); equal: the 4 blocks of 2000 bytes; larger: 14
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --blocksize=512 --udfrev=0x0150 img.img
mkdir m; mount -t udf -o loop,rw,shortad img.img m
head -c 2000 /dev/zero | tr '\0' A >m/f1; sync; umount m
cp img.img base.img
cp img.img equal.img
cp img.img larger.img
'''
EDITS = [
    {'structure': 'fileEntry of path /f1', 'field': 'logicalBlocksRecorded', 'offset': 64, 'size': 8, 'value': 0, 'at': 'path:/f1'},
    {'structure': 'fileEntry of path /f1', 'field': 'logicalBlocksRecorded', 'offset': 64, 'size': 8, 'value': 4, 'at': 'path:/f1', 'image': 'equal'},
    {'structure': 'fileEntry of path /f1', 'field': 'logicalBlocksRecorded', 'offset': 64, 'size': 8, 'value': 14, 'at': 'path:/f1', 'image': 'larger'},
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
CHECKS += [('fe:/f1', 64, 8, 0), ('fe:/f1', 56, 8, 2000), ('fe:/f1', 176, 4, 2000)]
CHECKS += tagged('fe:/f1', 0, '')
CHECKS += [('equal!fe:/f1', 64, 8, 4), ('equal!fe:/f1', 56, 8, 2000), ('equal!fe:/f1', 176, 4, 2000)]
CHECKS += tagged('fe:/f1', 0, 'equal!')
CHECKS += [('larger!fe:/f1', 64, 8, 14), ('larger!fe:/f1', 56, 8, 2000), ('larger!fe:/f1', 176, 4, 2000)]
CHECKS += tagged('fe:/f1', 0, 'larger!')
CHECKS += [('base!fe:/f1', 64, 8, 4)]     # the base count the values are set against
