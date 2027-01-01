# mkudffs defaults, 4 MiB (chosen). One image per variant value, both fields alike
CASE = 'UDF-VAL-FILE-008'; ROUTE = 0
HOST = r'''
# the base needs a Linux mount: HOST runs it in the pinned kernel's VM and takes the image back
cat >g.sh <<EOF
mount -t devtmpfs dev /dev 2>/dev/null || :
mkdir -p /tmp/b; cd /tmp/b
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop img.img /mnt
touch /mnt/f; sync; umount /mnt
cp img.img /job/
EOF
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --keep-job "$PWD/job" -- sh -eu "$PWD/g.sh"
cp job/img.img .; rm -rf job g.sh
for n in b c d; do cp img.img $n.img; done
'''
EDITS = [
    {'structure': 'extendedFileEntry', 'field': 'uid', 'offset': 36, 'size': 4, 'value': 4294967295, 'at': 'path:/f'},
    {'structure': 'extendedFileEntry', 'field': 'gid', 'offset': 40, 'size': 4, 'value': 4294967295, 'at': 'path:/f'},
    {'structure': 'extendedFileEntry', 'field': 'uid', 'offset': 36, 'size': 4, 'value': 0, 'at': 'path:/f', 'image': 'b'},
    {'structure': 'extendedFileEntry', 'field': 'gid', 'offset': 40, 'size': 4, 'value': 0, 'at': 'path:/f', 'image': 'b'},
    {'structure': 'extendedFileEntry', 'field': 'uid', 'offset': 36, 'size': 4, 'value': 1000, 'at': 'path:/f', 'image': 'c'},
    {'structure': 'extendedFileEntry', 'field': 'gid', 'offset': 40, 'size': 4, 'value': 1000, 'at': 'path:/f', 'image': 'c'},
    {'structure': 'extendedFileEntry', 'field': 'uid', 'offset': 36, 'size': 4, 'value': 4294967294, 'at': 'path:/f', 'image': 'd'},
    {'structure': 'extendedFileEntry', 'field': 'gid', 'offset': 40, 'size': 4, 'value': 4294967294, 'at': 'path:/f', 'image': 'd'},
]
CHECKSUM = 'recompute'

def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def num(b, o, s=4):
    return int.from_bytes(b[o:o + s], 'little')
def tags(loc, at=0):
    # tag CRC and tag checksum of the descriptor at byte `at` of the located structure
    return [(loc, at + 8, 2, lambda i: crc(i.get(loc)[at + 16:at + 16 + num(i.get(loc), at + 10, 2)])),
            (loc, at + 4, 1, lambda i: (sum(i.get(loc)[at:at + 4]) + sum(i.get(loc)[at + 5:at + 16])) & 0xFF)]
# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def ok(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0)
CHECKS = [
    ('fe:/f', 0, 2, 266),
    ('fe:/f', 56, 8, 0),
    ('fe:/f', 36, 4, 0xFFFFFFFF),
    ('fe:/f', 40, 4, 0xFFFFFFFF),
    *tags('fe:/f'),
    ('b!fe:/f', 0, 2, 266),
    ('b!fe:/f', 56, 8, 0),
    ('b!fe:/f', 36, 4, 0x0),
    ('b!fe:/f', 40, 4, 0x0),
    *tags('b!fe:/f'),
    ('c!fe:/f', 0, 2, 266),
    ('c!fe:/f', 56, 8, 0),
    ('c!fe:/f', 36, 4, 0x3E8),
    ('c!fe:/f', 40, 4, 0x3E8),
    *tags('c!fe:/f'),
    ('d!fe:/f', 0, 2, 266),
    ('d!fe:/f', 56, 8, 0),
    ('d!fe:/f', 36, 4, 0xFFFFFFFE),
    ('d!fe:/f', 40, 4, 0xFFFFFFFE),
    *tags('d!fe:/f'),
]
