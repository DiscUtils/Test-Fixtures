CASE = 'UDF-FE-010'; ROUTE = 1
# base built in HOST by the base case's driver steps (mounted on a local folder m): EDITS need HOST
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --blocksize=512 --udfrev=0x0150 img.img
mkdir m; mount -t udf -o loop,rw,shortad img.img m
head -c 2000 /dev/zero | tr '\0' A >m/f1; sync; umount m
'''
EDITS = [
    {'structure': 'fileEntry of path /f1', 'field': 'descTag.tagIdent', 'offset': 0, 'size': 2, 'value': 0x107, 'at': 'path:/f1'},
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
def use(i):
    f = i.get('fid:/f1')
    return i.pblock(le(f, 28, 2), le(f, 24, 4))
def holds(f):
    return ('avdp', 0, 2, lambda i: 2 if f(i) else 0)        # avdp bytes 0-1 are 2: the claim f holds
CHECKS = [holds(lambda i: le(use(i), 0, 2) == 263),
          holds(lambda i: le(use(i), 36, 4) == 0),                  # read as lengthAllocDescs of a USE: /f1's uid, 0
          holds(lambda i: le(use(i), 36, 4) <= i.bs - 40),
          holds(lambda i: le(use(i), 8, 2) == crc(use(i)[16:16 + le(use(i), 10, 2)])),
          holds(lambda i: use(i)[4] == (sum(use(i)[:4]) + sum(use(i)[5:16])) & 0xFF),
          holds(lambda i: use(i)[27] == 5 and le(use(i), 56, 8) == 2000)]     # the rest of the entry unchanged
