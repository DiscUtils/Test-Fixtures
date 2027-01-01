CASE = 'UDF-VAL-SYMLINK-002'; ROUTE = 2
# the base needs a Linux rw mount: run in the pinned kernel VM with the image as its disk
# record data offset 0 is byte 216 of the extended file entry (header 216, no extended attributes)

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
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --disk img.img -- sh -ec 'mount -t devtmpfs dev /dev 2>/dev/null || :; mount -t udf -o rw /dev/vda /mnt; ln -s /a/b /mnt/link; sync; umount /mnt'
'''
EDITS = [
    {'structure': 'allocation descriptors (in-ICB data) of /link', 'field': 'pathComponent byte(s)', 'offset': 216, 'size': 1, 'value': b'\x02', 'at': 'path:/link'},
]
CHECKSUM = 'recompute'
CHECKS = [
    ('fe:/link', 27, 1, 12),
    ('fe:/link', 34, 2, ('mask', 7, 3)),
    ('fe:/link', 208, 4, 0),
    ('fe:/link', 56, 8, 16),
    ('data:/link', 0, 16, b'\x02\x00\x00\x00\x05\x02\x00\x00\x08a\x05\x02\x00\x00\x08b'),
    *tags('fe:/link'),
]
