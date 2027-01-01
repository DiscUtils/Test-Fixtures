# base UDF-BASE-001 (EFE, L_EA 0: the short_ad is at byte 216)
CASE = 'UDF-VAL-EXTENT-006'; ROUTE = 2
HOST = r'''
# the base is a Linux driver route: HOST runs it in the pinned kernel's VM and takes the image back
cat >g.sh <<EOF
mount -t devtmpfs dev /dev 2>/dev/null || :
mkdir -p /tmp/b; cd /tmp/b
truncate -s 4M img.img; $MKUDFFS --blocksize=512 --media-type=hd img.img
mount -t udf -o loop,noadinicb,shortad img.img /mnt
head -c 512 /dev/zero | tr '\\0' A >/mnt/f
sync; umount /mnt
cp img.img /job/
EOF
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --keep-job "$PWD/job" -- sh -eu "$PWD/g.sh"
cp job/img.img .; rm -rf job g.sh
'''
EDITS = [
    {'structure': 'short_ad 0', 'field': 'extLength', 'offset': 216, 'size': 4, 'value': 2147484160, 'at': 'path:/f'},
    {'structure': 'short_ad 0', 'field': 'extPosition', 'offset': 220, 'size': 4, 'value': 0, 'at': 'path:/f'},
    {'structure': 'extendedFileEntry', 'field': 'logicalBlocksRecorded', 'offset': 72, 'size': 8, 'value': 0, 'at': 'path:/f'},
]
CHECKSUM = 'recompute'

def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def num(b, o, s):
    return int.from_bytes(b[o:o + s], 'little')
def tags(loc, at=0):
    # tag CRC and tag checksum of the descriptor at byte `at` of the located structure
    return [(loc, at + 8, 2, lambda i: crc(i.get(loc)[at + 16:at + 16 + num(i.get(loc), at + 10, 2)])),
            (loc, at + 4, 1, lambda i: (sum(i.get(loc)[at:at + 4]) + sum(i.get(loc)[at + 5:at + 16])) & 0xFF)]
CHECKS = [
    ('ad:/f:0', 0, 4, 0x80000200),
    ('ad:/f:0', 4, 4, 0),
    ('fe:/f', 72, 8, 0),
    ('fe:/f', 56, 8, 512),
    ('nads:/f', 0, 4, 1),
    ('fe:/f', 34, 2, ('mask', 7, 0)),
    ('data:/f', 0, 512, bytes(512)),
    *tags('fe:/f'),
]
