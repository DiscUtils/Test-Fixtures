CASE = 'UDF-TIME-005'; ROUTE = 0
# base built in HOST by the base case's driver steps (mounted on a local folder m): EDITS need HOST
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --blocksize=512 --udfrev=0x0150 img.img
mkdir m; mount -t udf -o loop,rw,shortad img.img m
head -c 2000 /dev/zero | tr '\0' A >m/f1; sync; umount m
'''
EDITS = [
    {'structure': 'fileEntry of path /f1', 'field': 'accessTime', 'offset': 72, 'size': 12, 'value': bytes.fromhex('000000000000000000000000'), 'at': 'path:/f1'},
    {'structure': 'fileEntry of path /f1', 'field': 'modificationTime', 'offset': 84, 'size': 12, 'value': bytes.fromhex('000000000000000000000000'), 'at': 'path:/f1'},
    {'structure': 'fileEntry of path /f1', 'field': 'attrTime', 'offset': 96, 'size': 12, 'value': bytes.fromhex('000000000000000000000000'), 'at': 'path:/f1'},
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
CHECKS = [('fe:/f1', 72, 12, bytes(12)), ('fe:/f1', 84, 12, bytes(12)), ('fe:/f1', 96, 12, bytes(12)), ('fe:/f1', 0, 2, 261), ('fe:/f1', 34, 2, ('mask', 7, 0)), ('data:/f1', 0, 2000, b'A' * 2000)]
CHECKS += tagged('fe:/f1')
