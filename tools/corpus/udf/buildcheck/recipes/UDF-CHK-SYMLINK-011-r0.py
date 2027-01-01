# base UDF-VAL-SYMLINK-003 (its GUEST steps). Variant 0x06 written. /link is an EFE (rev 2.01) with L_EA 0 and the
# data in the ICB, so data offset 10 is FE byte 216 + 10 = 226
CASE = 'UDF-CHK-SYMLINK-011'; ROUTE = 0
HOST = r'''
# the base is a Linux driver route: HOST runs it in the pinned kernel's VM and takes the image back
cat >g.sh <<EOF
mount -t devtmpfs dev /dev 2>/dev/null || :
mkdir -p /tmp/b; cd /tmp/b
truncate -s 4M img.img; $MKUDFFS --blocksize=512 --media-type=hd img.img
mount -t udf -o loop img.img /mnt
ln -s ../a/./b /mnt/link; sync; umount /mnt
cp img.img /job/
EOF
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --keep-job "$PWD/job" -- sh -eu "$PWD/g.sh"
cp job/img.img .; rm -rf job g.sh
'''
EDITS = [
    {'structure': 'pathComponent 2 of the file data of /link', 'field': 'componentType', 'offset': 226, 'size': 1, 'value': 6, 'at': 'path:/link'},
]
CHECKSUM = 'recompute'

def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')
def tagged(loc, base=0):
    """tag CRC and checksum of the descriptor at byte `base` of the locator's structure are right"""
    def sub(i):
        return i.get(loc)[base:]
    return [(loc, base + 8, 2, lambda i: crc(sub(i)[16:16 + le(sub(i), 10, 2)])),
            (loc, base + 4, 1, lambda i: (sum(sub(i)[:4]) + sum(sub(i)[5:16])) & 0xFF)]
def holds(cond):
    # a claim no single field holds: the anchor's tag identifier 2 when true, 0xFFFF expected when false
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0xFFFF)
CHECKS = [('fe:/link', 0, 2, 266), ('fe:/link', 27, 1, 12), ('fe:/link', 208, 4, 0), ('fe:/link', 34, 2, ('mask', 7, 3)),
    ('fe:/link', 56, 8, 20),
    ('data:/link', 0, 20, bytes.fromhex('03000000' '05020000' '0861' '06000000' '05020000' '0862'))] + tagged('fe:/link')
