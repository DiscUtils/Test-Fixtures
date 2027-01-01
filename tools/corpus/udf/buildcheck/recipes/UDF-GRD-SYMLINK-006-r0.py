CASE = 'UDF-GRD-SYMLINK-006'; ROUTE = 0
# base UDF-VAL-SYMLINK-001, in-ICB form (default mkudffs and mount)
HOST = r'''
# the base is made by the Linux driver: EDITS go with HOST only, so HOST boots the pinned kernel itself
cat >g.sh <<EOF
set -eu
mount -t devtmpfs dev /dev
mkdir -p /tmp/w; cd /tmp/w
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop img.img /mnt
ln -s target /mnt/link
sync; umount /mnt
sync; losetup -D
cp --sparse=always img.img /job/
EOF
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --keep-job "$PWD/job" -- sh "$PWD/g.sh"
cp --sparse=always job/img.img .
'''
EDITS = [
    {'structure': 'extendedFileEntry of /link', 'field': 'informationLength', 'offset': 56, 'size': 8, 'value': 0, 'at': 'path:/link'},
    {'structure': 'extendedFileEntry of /link', 'field': 'objectSize', 'offset': 64, 'size': 8, 'value': 0, 'at': 'path:/link'},
    {'structure': 'extendedFileEntry of /link', 'field': 'lengthAllocDescs', 'offset': 212, 'size': 4, 'value': 0, 'at': 'path:/link'},
]
CHECKSUM = 'recompute'

def u(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def cks(b):
    return (sum(b[:4]) + sum(b[5:16])) & 0xFF
def sealed(loc):
    """tag checksum and CRC of the descriptor hold"""
    return [(loc, 4, 1, lambda i: cks(i.get(loc))), (loc, 8, 2, lambda i: crc(i.get(loc)[16:16 + u(i.get(loc), 10, 2)]))]
def holds(cond):
    # reads the tag identifier of the file set descriptor (256) and expects it only when the condition holds
    return ('fsd', 0, 2, lambda i: 256 if cond(i) else 0)
def whole(b):
    return b[4] == cks(b) and u(b, 8, 2) == crc(b[16:16 + u(b, 10, 2)])
CHECKS = [
    ('fe:/link', 0, 2, 266),
    ('fe:/link', 27, 1, 12),
    ('fe:/link', 34, 2, ('mask', 7, 3)),
    ('fe:/link', 208, 4, 0),
    ('fe:/link', 56, 8, 0),
    ('fe:/link', 64, 8, 0),
    ('fe:/link', 212, 4, 0),
    ('fe:/link', 216, 11, b'\x05\x07\x00\x00\x08target'),
    *sealed('fe:/link'),
]
