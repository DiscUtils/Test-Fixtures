CASE = 'UDF-VAL-FILE-004'; ROUTE = 1
# base built in HOST by the base case's driver steps (mounted on a local folder m): EDITS need HOST
# img: in-ICB, short: short_ad, long: long_ad. The other ICB flag bits of a file Linux creates here are 0
# (inode.c:1934-1941), so the flags word is the type alone
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --blocksize=512 --udfrev=0x0150 img.img
mkdir m; mount -t udf -o loop,rw,shortad img.img m
head -c 2000 /dev/zero | tr '\0' A >m/f1; sync; umount m
cp img.img short.img
cp img.img long.img
'''
EDITS = [
    {'structure': 'fileEntry of path /f1', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 0, 'at': 'path:/f1'},
    {'structure': 'fileEntry of path /f1', 'field': 'logicalBlocksRecorded', 'offset': 64, 'size': 8, 'value': 0, 'at': 'path:/f1'},
    {'structure': 'fileEntry of path /f1', 'field': 'lengthAllocDescs', 'offset': 172, 'size': 4, 'value': 0, 'at': 'path:/f1'},
    {'structure': 'fileEntry of path /f1', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 160, 'at': 'path:/f1'},
    {'structure': 'fileEntry of path /f1', 'field': 'icbTag.flags', 'offset': 34, 'size': 2, 'value': 3, 'at': 'path:/f1'},
    {'structure': 'fileEntry of path /f1', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 0, 'at': 'path:/f1', 'image': 'short'},
    {'structure': 'fileEntry of path /f1', 'field': 'logicalBlocksRecorded', 'offset': 64, 'size': 8, 'value': 0, 'at': 'path:/f1', 'image': 'short'},
    {'structure': 'fileEntry of path /f1', 'field': 'lengthAllocDescs', 'offset': 172, 'size': 4, 'value': 0, 'at': 'path:/f1', 'image': 'short'},
    {'structure': 'fileEntry of path /f1', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 160, 'at': 'path:/f1', 'image': 'short'},
    {'structure': 'fileEntry of path /f1', 'field': 'icbTag.flags', 'offset': 34, 'size': 2, 'value': 0, 'at': 'path:/f1', 'image': 'short'},
    {'structure': 'fileEntry of path /f1', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 0, 'at': 'path:/f1', 'image': 'long'},
    {'structure': 'fileEntry of path /f1', 'field': 'logicalBlocksRecorded', 'offset': 64, 'size': 8, 'value': 0, 'at': 'path:/f1', 'image': 'long'},
    {'structure': 'fileEntry of path /f1', 'field': 'lengthAllocDescs', 'offset': 172, 'size': 4, 'value': 0, 'at': 'path:/f1', 'image': 'long'},
    {'structure': 'fileEntry of path /f1', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 160, 'at': 'path:/f1', 'image': 'long'},
    {'structure': 'fileEntry of path /f1', 'field': 'icbTag.flags', 'offset': 34, 'size': 2, 'value': 1, 'at': 'path:/f1', 'image': 'long'},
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
CHECKS += [('fe:/f1', 0, 2, 261), ('fe:/f1', 34, 2, 3), ('fe:/f1', 56, 8, 0), ('fe:/f1', 64, 8, 0), ('fe:/f1', 172, 4, 0), ('fe:/f1', 168, 4, 0), ('fe:/f1', 10, 2, 160)]
CHECKS += tagged('fe:/f1', 0, '')
CHECKS += [('short!fe:/f1', 0, 2, 261), ('short!fe:/f1', 34, 2, 0), ('short!fe:/f1', 56, 8, 0), ('short!fe:/f1', 64, 8, 0), ('short!fe:/f1', 172, 4, 0), ('short!fe:/f1', 168, 4, 0), ('short!fe:/f1', 10, 2, 160)]
CHECKS += tagged('fe:/f1', 0, 'short!')
CHECKS += [('long!fe:/f1', 0, 2, 261), ('long!fe:/f1', 34, 2, 1), ('long!fe:/f1', 56, 8, 0), ('long!fe:/f1', 64, 8, 0), ('long!fe:/f1', 172, 4, 0), ('long!fe:/f1', 168, 4, 0), ('long!fe:/f1', 10, 2, 160)]
CHECKS += tagged('fe:/f1', 0, 'long!')
