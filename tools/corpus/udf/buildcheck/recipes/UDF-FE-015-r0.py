# the CRC length the record states (176+24+5-16) is written as an edit: the editor recomputes over the stored length
CASE = 'UDF-FE-015'; ROUTE = 0
HOST = r'''
# the base is a Linux driver route: HOST runs it in the pinned kernel's VM and takes the image back
cat >g.sh <<EOF
mount -t devtmpfs dev /dev 2>/dev/null || :
mkdir -p /tmp/b; cd /tmp/b
truncate -s 4M img.img; $MKUDFFS --ad=inicb --udfrev=0x0150 img.img
mount -t udf -o loop,rw img.img /mnt
printf hello >/mnt/f1
sync; umount /mnt
cp *.img /job/
EOF
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --keep-job "$PWD/job" -- sh -eu "$PWD/g.sh"
cp job/*.img .; rm -rf job g.sh
'''
EDITS = [
    {'structure': 'fileEntry', 'field': 'lengthExtendedAttr', 'offset': 168, 'size': 4, 'value': 24, 'at': 'path:/f1'},
    {'structure': 'extended attributes', 'field': 'EA header', 'offset': 176, 'size': 24, 'value': bytes.fromhex('060100000700000000000000000000001800000018000000'), 'at': 'path:/f1'},
    {'structure': 'extended attributes', 'field': 'in-ICB data', 'offset': 200, 'size': 5, 'value': b'hello', 'at': 'path:/f1'},
    {'structure': 'fileEntry', 'field': 'descCRCLength', 'offset': 10, 'size': 2, 'value': 189, 'at': 'path:/f1'},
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
    ('fe:/f1', 0, 2, 261), ('fe:/f1', 34, 2, ('mask', 7, 3)), ('fe:/f1', 56, 8, 5), ('fe:/f1', 168, 4, 24), ('fe:/f1', 172, 4, 5),
    ('fe:/f1', 176, 24, bytes.fromhex('060100000700000000000000000000001800000018000000')),
    ('fe:/f1', 200, 5, b'hello'), ('data:/f1', 0, 5, b'hello'), ('fe:/f1', 10, 2, 189),
    *tags('fe:/f1'),
]
