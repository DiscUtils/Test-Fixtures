CASE = 'UDF-ICB-021'; ROUTE = 0
HOST = r'''
# the base is a Linux driver route: HOST runs it in the pinned kernel's VM and takes the image back
cat >g.sh <<EOF
mount -t devtmpfs dev /dev 2>/dev/null || :
mkdir -p /tmp/b; cd /tmp/b
truncate -s 4M img.img; $MKUDFFS  img.img
mount -t udf -o loop,rw img.img /mnt
: >/mnt/f
sync; umount /mnt
cp *.img /job/
EOF
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --keep-job "$PWD/job" -- sh -eu "$PWD/g.sh"
cp job/*.img .; rm -rf job g.sh
'''
EDITS = [
    {'structure': 'extendedFileEntry', 'field': 'tagIdent', 'offset': 0, 'size': 2, 'value': 259, 'at': 'path:/f'},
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
def ent(i):
    # the block the FID of /f points to (no longer a file entry, so lookup cannot follow it)
    f = i.get('fid:/f')
    return i.pblock(num(f, 28, 2), num(f, 24))
CHECKS = [
    ('fid:/f', 28, 2, 0),
    ok(lambda i: num(ent(i), 0, 2) == 259), ok(lambda i: num(ent(i), 20, 2) == 4),
    ok(lambda i: ent(i)[4] == (sum(ent(i)[:4]) + sum(ent(i)[5:16])) & 0xFF),
    ok(lambda i: num(ent(i), 8, 2) == crc(ent(i)[16:16 + num(ent(i), 10, 2)])),
]
