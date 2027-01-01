# 4 MiB (chosen). HOST makes abcd, writes the identifier into the FID and redoes the FID's CRC and checksum (the
# editor has no FID place); the edit writes the same bytes at root EFE byte 294 (header 216, parent FID 40, FID byte 38)
# and so redoes the root EFE's CRC and checksum
CASE = 'UDF-VAL-NAME-011'; ROUTE = 0
HOST = r'''
# the base needs a Linux mount: HOST runs it in the pinned kernel's VM and takes the image back
cat >g.sh <<EOF
mount -t devtmpfs dev /dev 2>/dev/null || :
mkdir -p /tmp/b; cd /tmp/b
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop img.img /mnt
: >/mnt/abcd; sync; umount /mnt
cp img.img /job/
EOF
/opt/corpus/vm/vm-run.sh --kernel 7.3-all --keep-job "$PWD/job" -- sh -eu "$PWD/g.sh"
cp job/img.img .; rm -rf job g.sh
python3 -I - img.img <<'EOF'
import sys
f = open(sys.argv[1], "r+b")
def rd(o, n):
    f.seek(o); return f.read(n)
def wr(o, b):
    f.seek(o); f.write(b)
def num(o, n=4):
    return int.from_bytes(rd(o, n), "little")
def put(o, v, n=4):
    wr(o, v.to_bytes(n, "little"))
for bs in (512, 2048):
    if num(256 * bs, 2) == 2 and num(256 * bs + 12) == 256:
        break
else:
    sys.exit("no anchor at block 256")
def seq(reserve=False):
    a = 256 * bs + (24 if reserve else 16)
    ln, loc = num(a), num(a + 4)
    out = {}
    for n in range(ln // bs):
        t = num((loc + n) * bs, 2)
        if t == 0:
            break
        out.setdefault(t, []).append(loc + n)
    return out
def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def retag(o):
    put(o + 8, crc(rd(o + 16, num(o + 10, 2))), 2)
    h = rd(o, 16)
    put(o + 4, (sum(h[:4]) + sum(h[5:])) & 255, 1)
def pstart():
    return num(seq()[5][0] * bs + 188)
root = (pstart() + num((pstart() + num(seq()[6][0] * bs + 252)) * bs + 404)) * bs
at = rd(root, bs).find(b"\x08abcd")
if at < 38:
    sys.exit("no FID abcd in the root EFE")
wr(root + at, bytes.fromhex("10d8000061"))
retag(root + at - 38)
EOF
'''
EDITS = [
    {'structure': 'fileIdentDesc (FID of abcd in the in-ICB root)', 'field': 'fileIdent', 'offset': 294, 'size': 5, 'value': b'\x10\xd8\x00\x00a', 'at': 'path:/'},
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
    ('fe:/', 0, 2, 266),
    ('fe:/', 34, 2, ('mask', 7, 3)),
    ('fe:/', 256, 2, 257),
    ('fe:/', 275, 1, 5),                   # lengthFileIdent
    ('fe:/', 292, 2, 0),                   # lengthOfImpUse
    ('fe:/', 294, 5, b'\x10\xd8\x00\x00a'),
    ('fe:/', 266, 2, 28),                  # FID descCRCLength unchanged
    *tags('fe:/', 256),
    *tags('fe:/'),
]
