# base UDF-VAL-EXTENT-007 (two files appended alternately, 38 blocks each)
CASE = 'UDF-DMG-EXTENT-008'; ROUTE = 0
HOST = r'''
# the base is a Linux driver route: HOST runs it in the pinned kernel's VM and takes the image back
cat >g.sh <<EOF
mount -t devtmpfs dev /dev 2>/dev/null || :
mkdir -p /tmp/b; cd /tmp/b
truncate -s 4M img.img; $MKUDFFS --blocksize=512 --media-type=hd img.img
mount -t udf -o loop,noadinicb,shortad img.img /mnt
head -c 512 /dev/zero | tr '\\0' A >chunk
i=0; while [ \$i -lt 38 ]; do cat chunk >>/mnt/a; cat chunk >>/mnt/b; i=\$((i+1)); done
sync; umount /mnt
cp img.img /job/
EOF
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --keep-job "$PWD/job" -- sh -eu "$PWD/g.sh"
cp job/img.img .; rm -rf job g.sh
'''
EDITS = [
    {'structure': 'allocExtDesc 0', 'field': 'lengthAllocDescs', 'offset': 20, 'size': 4, 'value': 0, 'at': 'aed:0:/a'},
    {'structure': 'allocExtDesc 0', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 8, 'at': 'aed:0:/a'},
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

def aed(i, path, n):
    a = i.ads(*i.lookup(path))[n]
    return i.pblock(a[3], a[4])
# a claim on an AED has no locator: compared against the anchor's tag identifier (2) when it holds, 0 when not
def holds(c):
    return 2 if c else 0
def aedtag(b):
    return (num(b, 8, 2) == crc(b[16:16 + num(b, 10, 2)])
            and b[4] == (sum(b[:4]) + sum(b[5:16])) & 0xFF)
CHECKS = [
    ('fe:/a', 34, 2, ('mask', 7, 0)),
    ('ad:/a:36', 0, 4, 0xC0000000 | 512),
    ('avdp', 0, 2, lambda i: holds(num(aed(i, '/a', 36), 0, 2) == 258)),
    ('avdp', 0, 2, lambda i: holds(num(aed(i, '/a', 36), 20, 4) == 0)),
    ('avdp', 0, 2, lambda i: holds(num(aed(i, '/a', 36), 10, 2) == 8)),
    ('avdp', 0, 2, lambda i: holds(aedtag(aed(i, '/a', 36)))),
    ('nads:/a', 0, 4, 37),
    ('fe:/a', 56, 8, 38 * 512),
]
