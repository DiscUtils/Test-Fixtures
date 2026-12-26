# offset 205 = FE byte 176 + EA offset 24 + 5 (deviceSpec reserved)
CASE = 'UDF-EA-016'; ROUTE = 0
HOST = r'''
# the base is a Linux driver route: HOST runs it in the pinned kernel's VM and takes the image back
cat >g.sh <<EOF
mount -t devtmpfs dev /dev 2>/dev/null || :
mkdir -p /tmp/b; cd /tmp/b
$MKUDFFS --new-file --udfrev=0x0150 img.img 4096
mount -t udf -o loop,rw img.img /mnt
mknod /mnt/dev0 c 1 3
sync; umount /mnt
cp *.img /job/
EOF
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --keep-job "$PWD/job" -- sh -eu "$PWD/g.sh"
cp job/*.img .; rm -rf job g.sh
'''
EDITS = [
    {'structure': 'deviceSpec genericFormat', 'field': 'reserved', 'offset': 205, 'size': 3, 'value': b'\xff\xff\xff', 'at': 'path:/dev0'},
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
    ('fe:/dev0', 0, 2, 261), ('fe:/dev0', 27, 1, 7), ('fe:/dev0', 176, 2, 262),

    ('fe:/dev0', 168, 4, 80), ('fe:/dev0', 192, 4, 0xFFFFFFFF), ('fe:/dev0', 196, 4, 0xFFFFFFFF),
    ('fe:/dev0', 200, 4, 12), ('fe:/dev0', 204, 1, 1), ('fe:/dev0', 205, 3, b'\xff\xff\xff'),
    ('fe:/dev0', 208, 4, 56), ('fe:/dev0', 212, 4, 32), ('fe:/dev0', 216, 4, 1), ('fe:/dev0', 220, 4, 3),
    *tags('fe:/dev0'),
]
