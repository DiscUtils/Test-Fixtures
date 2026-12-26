CASE = 'UDF-FE-008'; ROUTE = 0
# base built in HOST by the base case's driver steps (mounted on a local folder m): EDITS need HOST
# the '*UDF ...' identifier is left open by the record: '*UDF LV Info' chosen; bytes as the record's hex
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --blocksize=512 --udfrev=0x0150 img.img
mkdir m; mount -t udf -o loop,rw,shortad img.img m
head -c 2000 /dev/zero | tr '\0' A >m/f1; sync; umount m
cp img.img linux.img
cp img.img udf.img
'''
EDITS = [
    {'structure': 'fileEntry of path /f1', 'field': 'impIdent', 'offset': 128, 'size': 32, 'value': bytes.fromhex('002a4f7468657220554446205772697465720000000000000400000000000000'), 'at': 'path:/f1'},
    {'structure': 'fileEntry of path /f1', 'field': 'impIdent', 'offset': 128, 'size': 32, 'value': bytes.fromhex('002a4c696e757820554446465300000000000000000000000400000000000000'), 'at': 'path:/f1', 'image': 'linux'},
    {'structure': 'fileEntry of path /f1', 'field': 'impIdent', 'offset': 128, 'size': 32, 'value': bytes.fromhex('002a554446204c5620496e666f00000000000000000000005001040000000000'), 'at': 'path:/f1', 'image': 'udf'},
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
CHECKS += [('fe:/f1', 128, 32, bytes.fromhex('002a4f7468657220554446205772697465720000000000000400000000000000')), ('fe:/f1', 56, 8, 2000)]
CHECKS += tagged('fe:/f1', 0, '')
CHECKS += [('linux!fe:/f1', 128, 32, bytes.fromhex('002a4c696e757820554446465300000000000000000000000400000000000000')), ('linux!fe:/f1', 56, 8, 2000)]
CHECKS += tagged('fe:/f1', 0, 'linux!')
CHECKS += [('udf!fe:/f1', 128, 32, bytes.fromhex('002a554446204c5620496e666f00000000000000000000005001040000000000')), ('udf!fe:/f1', 56, 8, 2000)]
CHECKS += tagged('fe:/f1', 0, 'udf!')
