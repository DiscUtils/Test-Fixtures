CASE = 'UDF-VAL-TIME-005'; ROUTE = 0
# base built in HOST by the base case's driver steps (mounted on a local folder m): EDITS need HOST
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --blocksize=512 --udfrev=0x0150 img.img
mkdir m; mount -t udf -o loop,rw,shortad img.img m
head -c 2000 /dev/zero | tr '\0' A >m/f1; sync; umount m
cp img.img base.img
cp img.img cs.img
cp img.img hus.img
cp img.img us.img
cp img.img ff.img
'''
EDITS = [
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'centiseconds', 'offset': 93, 'size': 1, 'value': 99, 'at': 'path:/f1'},
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'hundredsOfMicroseconds', 'offset': 94, 'size': 1, 'value': 99, 'at': 'path:/f1'},
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'microseconds', 'offset': 95, 'size': 1, 'value': 99, 'at': 'path:/f1'},
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'centiseconds', 'offset': 93, 'size': 1, 'value': 100, 'at': 'path:/f1', 'image': 'cs'},
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'hundredsOfMicroseconds', 'offset': 94, 'size': 1, 'value': 99, 'at': 'path:/f1', 'image': 'cs'},
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'microseconds', 'offset': 95, 'size': 1, 'value': 99, 'at': 'path:/f1', 'image': 'cs'},
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'centiseconds', 'offset': 93, 'size': 1, 'value': 99, 'at': 'path:/f1', 'image': 'hus'},
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'hundredsOfMicroseconds', 'offset': 94, 'size': 1, 'value': 100, 'at': 'path:/f1', 'image': 'hus'},
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'microseconds', 'offset': 95, 'size': 1, 'value': 99, 'at': 'path:/f1', 'image': 'hus'},
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'centiseconds', 'offset': 93, 'size': 1, 'value': 99, 'at': 'path:/f1', 'image': 'us'},
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'hundredsOfMicroseconds', 'offset': 94, 'size': 1, 'value': 99, 'at': 'path:/f1', 'image': 'us'},
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'microseconds', 'offset': 95, 'size': 1, 'value': 100, 'at': 'path:/f1', 'image': 'us'},
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'centiseconds', 'offset': 93, 'size': 1, 'value': 255, 'at': 'path:/f1', 'image': 'ff'},
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'hundredsOfMicroseconds', 'offset': 94, 'size': 1, 'value': 255, 'at': 'path:/f1', 'image': 'ff'},
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'microseconds', 'offset': 95, 'size': 1, 'value': 255, 'at': 'path:/f1', 'image': 'ff'},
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
STAMP = {}
def keep(i):
    STAMP['s'] = i.get('fe:/f1')[84:96]
    return STAMP['s']
def same(p, off, size):
    """the rest of the modificationTime stamp is as in the unedited base (the first row reads it)"""
    return [('base!fe:/f1', 84, 12, keep)] + [(p + 'fe:/f1', o, 1, lambda i, o=o: STAMP['s'][o - 84:o - 83])
            for o in range(84, 96) if not off <= o < off + size]
CHECKS = []
CHECKS += [('fe:/f1', 93, 3, bytes([99, 99, 99]))]
CHECKS += same('', 93, 3)
CHECKS += tagged('fe:/f1', 0, '')
CHECKS += [('cs!fe:/f1', 93, 3, bytes([100, 99, 99]))]
CHECKS += same('cs!', 93, 3)
CHECKS += tagged('fe:/f1', 0, 'cs!')
CHECKS += [('hus!fe:/f1', 93, 3, bytes([99, 100, 99]))]
CHECKS += same('hus!', 93, 3)
CHECKS += tagged('fe:/f1', 0, 'hus!')
CHECKS += [('us!fe:/f1', 93, 3, bytes([99, 99, 100]))]
CHECKS += same('us!', 93, 3)
CHECKS += tagged('fe:/f1', 0, 'us!')
CHECKS += [('ff!fe:/f1', 93, 3, bytes([255, 255, 255]))]
CHECKS += same('ff!', 93, 3)
CHECKS += tagged('fe:/f1', 0, 'ff!')
