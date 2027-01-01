CASE = 'UDF-VAL-TIME-001'; ROUTE = 0
# base built in HOST by the base case's driver steps (mounted on a local folder m): EDITS need HOST
# img: +60; zero: 0; neg: -300; max: +1440; min: -1440
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --blocksize=512 --udfrev=0x0150 img.img
mkdir m; mount -t udf -o loop,rw,shortad img.img m
head -c 2000 /dev/zero | tr '\0' A >m/f1; sync; umount m
cp img.img base.img
cp img.img zero.img
cp img.img neg.img
cp img.img max.img
cp img.img min.img
'''
EDITS = [
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'typeAndTimezone', 'offset': 84, 'size': 2, 'value': 0x103C, 'at': 'path:/f1'},
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'typeAndTimezone', 'offset': 84, 'size': 2, 'value': 0x1000, 'at': 'path:/f1', 'image': 'zero'},
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'typeAndTimezone', 'offset': 84, 'size': 2, 'value': 0x1ED4, 'at': 'path:/f1', 'image': 'neg'},
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'typeAndTimezone', 'offset': 84, 'size': 2, 'value': 0x15A0, 'at': 'path:/f1', 'image': 'max'},
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'typeAndTimezone', 'offset': 84, 'size': 2, 'value': 0x1A60, 'at': 'path:/f1', 'image': 'min'},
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
CHECKS += [('fe:/f1', 84, 2, 4156)]
CHECKS += same('', 84, 2)
CHECKS += tagged('fe:/f1', 0, '')
CHECKS += [('zero!fe:/f1', 84, 2, 4096)]
CHECKS += same('zero!', 84, 2)
CHECKS += tagged('fe:/f1', 0, 'zero!')
CHECKS += [('neg!fe:/f1', 84, 2, 7892)]
CHECKS += same('neg!', 84, 2)
CHECKS += tagged('fe:/f1', 0, 'neg!')
CHECKS += [('max!fe:/f1', 84, 2, 5536)]
CHECKS += same('max!', 84, 2)
CHECKS += tagged('fe:/f1', 0, 'max!')
CHECKS += [('min!fe:/f1', 84, 2, 6752)]
CHECKS += same('min!', 84, 2)
CHECKS += tagged('fe:/f1', 0, 'min!')
CHECKS += [('base!fe:/f1', 86, 2, ('ne', 0))]     # the base wrote a real time
