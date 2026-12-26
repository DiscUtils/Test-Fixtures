# one image per variant the record lists: img strategy 0, v1 1, v2 2, v3 3
CASE = 'UDF-ICB-023'; ROUTE = 0
HOST = r'''
# the base is a Linux driver route: HOST runs it in the pinned kernel's VM and takes the image back
cat >g.sh <<EOF
mount -t devtmpfs dev /dev 2>/dev/null || :
mkdir -p /tmp/b; cd /tmp/b
truncate -s 4M img.img; $MKUDFFS --media-type=hd --blocksize=2048 img.img
mount -t udf -o loop,rw img.img /mnt
printf data >/mnt/f
sync; umount /mnt
cp *.img /job/
EOF
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --keep-job "$PWD/job" -- sh -eu "$PWD/g.sh"
cp job/*.img .; rm -rf job g.sh
cp img.img v1.img; cp img.img v2.img; cp img.img v3.img
'''
EDITS = [
    {'structure': 'fileEntry icbTag', 'field': 'strategyType', 'offset': 20, 'size': 2, 'value': 0, 'at': 'path:/f'},
    {'structure': 'fileEntry icbTag', 'field': 'strategyType', 'offset': 20, 'size': 2, 'value': 1, 'at': 'path:/f', 'image': 'v1'},
    {'structure': 'fileEntry icbTag', 'field': 'strategyType', 'offset': 20, 'size': 2, 'value': 2, 'at': 'path:/f', 'image': 'v2'},
    {'structure': 'fileEntry icbTag', 'field': 'strategyType', 'offset': 20, 'size': 2, 'value': 3, 'at': 'path:/f', 'image': 'v3'},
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
    k = loc.split('!')[-1]
    return [(loc, at + 8, 2, lambda i: crc(i.get(k)[at + 16:at + 16 + num(i.get(k), at + 10, 2)])),
            (loc, at + 4, 1, lambda i: (sum(i.get(k)[at:at + 4]) + sum(i.get(k)[at + 5:at + 16])) & 0xFF)]
def ok(cond):
    # a claim no locator reaches: expected 2 (the anchor's tag identifier) when true, 0 when false
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0)
CHECKS = [
    ('img!fe:/f', 20, 2, 0), ('img!fe:/f', 56, 8, 4), *tags('img!fe:/f'),
    ('v1!fe:/f', 20, 2, 1), ('v1!fe:/f', 56, 8, 4), *tags('v1!fe:/f'),
    ('v2!fe:/f', 20, 2, 2), ('v2!fe:/f', 56, 8, 4), *tags('v2!fe:/f'),
    ('v3!fe:/f', 20, 2, 3), ('v3!fe:/f', 56, 8, 4), *tags('v3!fe:/f'),
]
