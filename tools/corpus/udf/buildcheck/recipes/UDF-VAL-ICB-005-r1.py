CASE = 'UDF-VAL-ICB-005'; ROUTE = 1
# base: UDF-BASE-011-r0
# DOUBT the record creates an empty /subject on an image that already holds /subject with data: the file is truncated here
def le(b): return int.from_bytes(b, 'little')
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def csum(b): return (sum(b[:4]) + sum(b[5:16])) & 0xFF
def sealed(loc):     # CRC and tag checksum recomputed
    return [(loc, 8, 2, lambda i: crc(i.get(loc)[16:16 + le(i.get(loc)[10:12])])), (loc, 4, 1, lambda i: csum(i.get(loc)))]
def blk(i, n): return i.block(i.pstart(0) + n)            # block n of partition 0
def good(b): return b[4] == csum(b) and le(b[8:10]) == crc(b[16:16 + le(b[10:12])])
def holds(f): return ('avdp', 0, 2, lambda i: 2 if f(i) else 0)     # a claim over blocks no locator reaches (2: it holds)
HOST = r'''
truncate -s 4M img.img; $MKUDFFS img.img
# the base needs a Linux 7.3 rw mount: run in the VM with the image as its disk
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --disk img.img -- sh -ec 'mount -t devtmpfs dev /dev 2>/dev/null || :; mount -t udf -o rw /dev/vda /mnt; echo data >/mnt/subject; : >/mnt/subject; sync; umount /mnt'
'''
EDITS = [
    {'structure': 'extendedFileEntry (the file entry of path /subject)', 'field': 'icbTag.fileType', 'offset': 27, 'size': 1, 'value': 9, 'at': 'path:/subject'},
]
CHECKSUM = 'recompute'
CHECKS = [
    ('fe:/subject', 0, 2, 266),
    ('fe:/subject', 27, 1, 0x09),
    *sealed('fe:/subject'),
    ('fid:/subject', 18, 1, 0),
    ('fe:/subject', 56, 8, 0),
    ('fe:/subject', 212, 4, 0),
]
