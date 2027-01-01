CASE = 'UDF-VAL-TIME-003'; ROUTE = 0
# base built in HOST by the base case's driver steps (mounted on a local folder m): EDITS need HOST
# type 0, 2, 3 with 60 in the low 12 bits
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --blocksize=512 --udfrev=0x0150 img.img
mkdir m; mount -t udf -o loop,rw,shortad img.img m
head -c 2000 /dev/zero | tr '\0' A >m/f1; sync; umount m
cp img.img base.img
cp img.img t2.img
cp img.img t3.img
'''
EDITS = [
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'typeAndTimezone', 'offset': 84, 'size': 2, 'value': 60, 'at': 'path:/f1'},
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'typeAndTimezone', 'offset': 84, 'size': 2, 'value': 0x203C, 'at': 'path:/f1', 'image': 't2'},
    {'structure': 'fileEntry of path /f1 (modificationTime)', 'field': 'typeAndTimezone', 'offset': 84, 'size': 2, 'value': 0x303C, 'at': 'path:/f1', 'image': 't3'},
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
CHECKS += [('fe:/f1', 84, 2, 60)]
CHECKS += same('', 84, 2)
CHECKS += tagged('fe:/f1', 0, '')
CHECKS += [('t2!fe:/f1', 84, 2, 8252)]
CHECKS += same('t2!', 84, 2)
CHECKS += tagged('fe:/f1', 0, 't2!')
CHECKS += [('t3!fe:/f1', 84, 2, 12348)]
CHECKS += same('t3!', 84, 2)
CHECKS += tagged('fe:/f1', 0, 't3!')
CHECKS += [('base!fe:/f1', 86, 2, ('ne', 0))]     # the base wrote a real time
