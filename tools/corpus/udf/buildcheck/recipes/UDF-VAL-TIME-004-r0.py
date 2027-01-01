CASE = 'UDF-VAL-TIME-004'; ROUTE = 0
# base built in HOST by the base case's driver steps (mounted on a local folder m): EDITS need HOST
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --blocksize=512 --udfrev=0x0150 img.img
mkdir m; mount -t udf -o loop,rw,shortad img.img m
head -c 2000 /dev/zero | tr '\0' A >m/f1; sync; umount m
cp img.img base.img
cp img.img y1970.img
cp img.img y1969.img
cp img.img y2106.img
cp img.img y9999.img
cp img.img y0.img
cp img.img y1.img
'''
EDITS = [
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'year', 'offset': 86, 'size': 2, 'value': 0x7F6, 'at': 'path:/f1'},
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'year', 'offset': 86, 'size': 2, 'value': 0x7B2, 'at': 'path:/f1', 'image': 'y1970'},
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'year', 'offset': 86, 'size': 2, 'value': 0x7B1, 'at': 'path:/f1', 'image': 'y1969'},
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'year', 'offset': 86, 'size': 2, 'value': 0x83A, 'at': 'path:/f1', 'image': 'y2106'},
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'year', 'offset': 86, 'size': 2, 'value': 0x270F, 'at': 'path:/f1', 'image': 'y9999'},
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'year', 'offset': 86, 'size': 2, 'value': 0, 'at': 'path:/f1', 'image': 'y0'},
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'year', 'offset': 86, 'size': 2, 'value': 1, 'at': 'path:/f1', 'image': 'y1'},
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
CHECKS += [('fe:/f1', 86, 2, 2038)]
CHECKS += same('', 86, 2)
CHECKS += tagged('fe:/f1', 0, '')
CHECKS += [('y1970!fe:/f1', 86, 2, 1970)]
CHECKS += same('y1970!', 86, 2)
CHECKS += tagged('fe:/f1', 0, 'y1970!')
CHECKS += [('y1969!fe:/f1', 86, 2, 1969)]
CHECKS += same('y1969!', 86, 2)
CHECKS += tagged('fe:/f1', 0, 'y1969!')
CHECKS += [('y2106!fe:/f1', 86, 2, 2106)]
CHECKS += same('y2106!', 86, 2)
CHECKS += tagged('fe:/f1', 0, 'y2106!')
CHECKS += [('y9999!fe:/f1', 86, 2, 9999)]
CHECKS += same('y9999!', 86, 2)
CHECKS += tagged('fe:/f1', 0, 'y9999!')
CHECKS += [('y0!fe:/f1', 86, 2, 0)]
CHECKS += same('y0!', 86, 2)
CHECKS += tagged('fe:/f1', 0, 'y0!')
CHECKS += [('y1!fe:/f1', 86, 2, 1)]
CHECKS += same('y1!', 86, 2)
CHECKS += tagged('fe:/f1', 0, 'y1!')
CHECKS += [('base!fe:/f1', 86, 2, ('ne', 0))]     # the base wrote a real time
