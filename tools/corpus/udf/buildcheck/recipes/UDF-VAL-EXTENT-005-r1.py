# base UDF-VAL-EXTENT-004 (EFE, 100 bytes in the ICB); blocksize 512, no EAs: limit 512 - 216 = 296
CASE = 'UDF-VAL-EXTENT-005'; ROUTE = 1
HOST = r'''
# the base is a Linux driver route: HOST runs it in the pinned kernel's VM and takes the image back
cat >g.sh <<EOF
mount -t devtmpfs dev /dev 2>/dev/null || :
mkdir -p /tmp/b; cd /tmp/b
truncate -s 4M img.img; $MKUDFFS --blocksize=512 --media-type=hd img.img
mount -t udf -o loop img.img /mnt
head -c 100 /dev/zero | tr '\\0' A >/mnt/f
sync; umount /mnt
cp img.img /job/
EOF
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --keep-job "$PWD/job" -- sh -eu "$PWD/g.sh"
cp job/img.img .; rm -rf job g.sh
'''
EDITS = [
    {'structure': 'extendedFileEntry', 'field': 'descCRCLength', 'offset': 10, 'size': 2, 'value': 496, 'at': 'path:/f'},
    {'structure': 'extendedFileEntry', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 296, 'at': 'path:/f'},
    {'structure': 'extendedFileEntry', 'field': 'objectSize', 'offset': 64, 'size': 8, 'value': 296, 'at': 'path:/f'},
    {'structure': 'extendedFileEntry', 'field': 'lengthAllocDescs', 'offset': 212, 'size': 4, 'value': 296, 'at': 'path:/f'},
    {'structure': 'allocation descriptors (in-ICB data)', 'field': 'in-ICB data', 'offset': 216, 'size': 296, 'value': b'A' * 296, 'at': 'path:/f'},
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
    ('fe:/f', 0, 2, 266),
    ('fe:/f', 34, 2, ('mask', 7, 3)),
    ('fe:/f', 208, 4, 0),
    ('fe:/f', 56, 8, 296),
    ('fe:/f', 64, 8, 296),
    ('fe:/f', 212, 4, 296),
    ('fe:/f', 10, 2, 496),
    ('fe:/f', 216, 296, b'A' * 296),
    ('data:/f', 0, 296, b'A' * 296),
    *tags('fe:/f'),
]
