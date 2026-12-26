CASE = 'UDF-FE-005'; ROUTE = 0
# base built in HOST by the base case's driver steps (mounted on a local folder m): EDITS need HOST
# img: 2^32; zero: 0; big: 2^63
MOUNTALL = True      # breakcheck.py mounts every image, not only img.img
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --blocksize=512 --udfrev=0x0150 img.img
mkdir m; mount -t udf -o loop,rw,shortad img.img m
head -c 2000 /dev/zero | tr '\0' A >m/f1; sync; umount m
cp img.img zero.img
cp img.img big.img
'''
EDITS = [
    {'structure': 'fileEntry of path /f1', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 0x100000000, 'at': 'path:/f1'},
    {'structure': 'fileEntry of path /f1', 'field': 'logicalBlocksRecorded', 'offset': 64, 'size': 8, 'value': 0, 'at': 'path:/f1'},
    {'structure': 'fileEntry of path /f1', 'field': 'lengthAllocDescs', 'offset': 172, 'size': 4, 'value': 40, 'at': 'path:/f1'},
    {'structure': 'allocation descriptors of path /f1', 'field': 'five sparse short_ads (AD area offset 0)', 'offset': 176, 'size': 40, 'value': bytes.fromhex('00feffbf0000000000feffbf0000000000feffbf0000000000feffbf000000000008008000000000'), 'at': 'path:/f1'},
    {'structure': 'fileEntry of path /f1', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 200, 'at': 'path:/f1'},
    {'structure': 'fileEntry of path /f1', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 0, 'at': 'path:/f1', 'image': 'zero'},
    {'structure': 'fileEntry of path /f1', 'field': 'logicalBlocksRecorded', 'offset': 64, 'size': 8, 'value': 0, 'at': 'path:/f1', 'image': 'zero'},
    {'structure': 'fileEntry of path /f1', 'field': 'lengthAllocDescs', 'offset': 172, 'size': 4, 'value': 0, 'at': 'path:/f1', 'image': 'zero'},
    {'structure': 'fileEntry of path /f1', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 160, 'at': 'path:/f1', 'image': 'zero'},
    {'structure': 'fileEntry of path /f1', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 0x8000000000000000, 'at': 'path:/f1', 'image': 'big'},
    {'structure': 'fileEntry of path /f1', 'field': 'lengthAllocDescs', 'offset': 172, 'size': 4, 'value': 8, 'at': 'path:/f1', 'image': 'big'},
    {'structure': 'fileEntry of path /f1', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 168, 'at': 'path:/f1', 'image': 'big'},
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
CHECKS += [('fe:/f1', 56, 8, 4294967296), ('fe:/f1', 172, 4, 40), ('fe:/f1', 10, 2, 200), ('fe:/f1', 34, 2, ('mask', 7, 0))]
CHECKS += [('fe:/f1', 64, 8, 0)]
CHECKS += [('fe:/f1', 176, 40, bytes.fromhex('00feffbf0000000000feffbf0000000000feffbf0000000000feffbf000000000008008000000000')),
           ('fe:/f1', 56, 8, lambda i: sum(le(i.get('fe:/f1'), 176 + 8 * k, 4) & 0x3FFFFFFF for k in range(5)))]
CHECKS += tagged('fe:/f1', 0, '')
CHECKS += [('zero!fe:/f1', 56, 8, 0), ('zero!fe:/f1', 172, 4, 0), ('zero!fe:/f1', 10, 2, 160), ('zero!fe:/f1', 34, 2, ('mask', 7, 0))]
CHECKS += [('zero!fe:/f1', 64, 8, 0)]
CHECKS += tagged('fe:/f1', 0, 'zero!')
CHECKS += [('big!fe:/f1', 56, 8, 9223372036854775808), ('big!fe:/f1', 172, 4, 8), ('big!fe:/f1', 10, 2, 168), ('big!fe:/f1', 34, 2, ('mask', 7, 0))]
CHECKS += [('big!fe:/f1', 64, 8, ('ne', 0)), ('big!fe:/f1', 176, 4, 2000)]     # base values kept: extents do not match 2^63
CHECKS += tagged('fe:/f1', 0, 'big!')
