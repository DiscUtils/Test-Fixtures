# base: fresh image of mkudffs defaults, 3 files and 2 directories made by Linux. numFiles/numDirs are impl-use offsets
# 32 and 36: LVID bytes 120 and 124 (one partition)
CASE = 'UDF-LVID-019'; ROUTE = 0
HOST = r'''
# the base is a Linux driver route: HOST runs it in the pinned kernel's VM and takes the image back
cat >g.sh <<EOF
mount -t devtmpfs dev /dev 2>/dev/null || :
mkdir -p /tmp/b; cd /tmp/b
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop,rw img.img /mnt
touch /mnt/a /mnt/b /mnt/c; mkdir /mnt/d1 /mnt/d2
sync; umount /mnt
cp img.img /job/
EOF
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --keep-job "$PWD/job" -- sh -eu "$PWD/g.sh"
cp job/img.img .; rm -rf job g.sh
'''
EDITS = [
    {'structure': 'logicalVolIntegrityDescImpUse', 'field': 'numFiles', 'offset': 120, 'size': 4, 'value': 0, 'at': 'lvid'},
    {'structure': 'logicalVolIntegrityDescImpUse', 'field': 'numDirs', 'offset': 124, 'size': 4, 'value': 1, 'at': 'lvid'},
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
CHECKS = [('lvid', 72, 4, 1), ('lvidiu', 32, 4, 0), ('lvidiu', 36, 4, 1), ('nfids:/', 0, 4, 6),
    ('fe:/a', 27, 1, 5), ('fe:/b', 27, 1, 5), ('fe:/c', 27, 1, 5), ('fe:/d1', 27, 1, 4), ('fe:/d2', 27, 1, 4)] + tagged('lvid')
