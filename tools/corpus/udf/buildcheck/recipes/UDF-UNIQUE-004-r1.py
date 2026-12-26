CASE = 'UDF-UNIQUE-004'; ROUTE = 1
# the base needs a Linux rw mount: run in the pinned kernel VM with the image as its disk
# image fe: the record FE variant (--udfrev=0x0150, uniqueID at 160)

def le(b): return int.from_bytes(b, 'little')
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def csum(b): return (sum(b[:4]) + sum(b[5:16])) & 0xFF
def good(b): return b[4] == csum(b) and le(b[8:10]) == crc(b[16:16 + le(b[10:12])])
def tags(loc):     # tag CRC and tag checksum of the located descriptor
    return [(loc, 8, 2, lambda i: crc(i.get(loc)[16:16 + le(i.get(loc)[10:12])])), (loc, 4, 1, lambda i: csum(i.get(loc)))]
def holds(f): return ('avdp', 0, 2, lambda i: 2 if f(i) else 0)     # a claim no locator reaches (2: it holds)
HOST = r'''
truncate -s 4M img.img; $MKUDFFS img.img
truncate -s 4M fe.img; $MKUDFFS --udfrev=0x0150 fe.img
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --disk img.img -- sh -ec 'mount -t devtmpfs dev /dev 2>/dev/null || :; mount -t udf -o rw /dev/vda /mnt; echo hello >/mnt/a; sync; umount /mnt'
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --disk fe.img -- sh -ec 'mount -t devtmpfs dev /dev 2>/dev/null || :; mount -t udf -o rw /dev/vda /mnt; echo hello >/mnt/a; sync; umount /mnt'
'''
EDITS = [
    {'structure': 'extendedFileEntry of /a', 'field': 'uniqueID', 'offset': 200, 'size': 8, 'value': 5, 'at': 'path:/a'},
    {'structure': 'fileEntry of /a', 'field': 'uniqueID', 'offset': 160, 'size': 8, 'value': 5, 'at': 'path:/a', 'image': 'fe'},
]
CHECKSUM = 'recompute'
CHECKS = [
    ('fe:/a', 0, 2, 266),
    ('fe:/a', 200, 8, 5),
    ('fe:/', 200, 8, 0),
    *tags('fe:/a'),
    ('lvid', 40, 8, ('ne', 0)),
    ('fe!fe:/a', 0, 2, 261),
    ('fe!fe:/a', 160, 8, 5),
    ('fe!fe:/', 160, 8, 0),
    *tags('fe!fe:/a'),
]
