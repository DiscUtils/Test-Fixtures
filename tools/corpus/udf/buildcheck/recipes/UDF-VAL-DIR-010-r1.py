# base: the case's writer route (recipes/UDF-VAL-DIR-010-r0.py)
CASE = 'UDF-VAL-DIR-010'; ROUTE = 1
HOST = r'''
# the base is a Linux driver route: HOST runs it in the pinned kernel's VM and takes the image back
cat >g.sh <<EOF
mount -t devtmpfs dev /dev 2>/dev/null || :
mkdir -p /tmp/b; cd /tmp/b
truncate -s 4M img.img; $MKUDFFS --udfrev=0x0150 --blocksize=2048 --ad=short img.img
mount -t udf -o loop,rw img.img /mnt
: >/mnt/a; ln /mnt/a /mnt/b
sync; umount /mnt
cp *.img /job/
EOF
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --keep-job "$PWD/job" -- sh -eu "$PWD/g.sh"
cp job/*.img .; rm -rf job g.sh
'''
EDITS = [
    {'structure': 'fileEntry', 'field': 'fileLinkCount', 'offset': 48, 'size': 2, 'value': 1, 'at': 'path:/a'},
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
    ('fid:/b', 24, 6, lambda i: i.get('fid:/a')[24:30]), ('fe:/a', 48, 2, 1),
    *tags('fe:/a'),
]
