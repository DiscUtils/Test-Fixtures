# 4 MiB (chosen). The stream directory's block number is the base's (FSD byte 468): HOST writes it to root EFE byte 156;
# the edits set the other two fields and recompute
CASE = 'UDF-VAL-STREAM-001'; ROUTE = 0
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --udfrev=0x0201 img.img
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
fsd = (pstart() + num(seq()[6][0] * bs + 252)) * bs
root = (pstart() + num(fsd + 404)) * bs
if num(fsd + 464) != 512 or num(root, 2) != 266:
    sys.exit("no 512-byte system stream directory or no root EFE")
put(root + 156, num(fsd + 468))
EOF
'''
EDITS = [
    {'structure': 'extendedFileEntry of /', 'field': 'streamDirectoryICB.extLength', 'offset': 152, 'size': 4, 'value': 512, 'at': 'path:/'},
    {'structure': 'extendedFileEntry of /', 'field': 'streamDirectoryICB.partitionReferenceNum', 'offset': 160, 'size': 2, 'value': 0, 'at': 'path:/'},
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
    ('fsd', 464, 4, 512),
    ('fe:/', 152, 4, lambda i: i.get('fsd')[464:468]),
    ('fe:/', 156, 4, lambda i: i.get('fsd')[468:472]),
    ('fe:/', 160, 2, lambda i: i.get('fsd')[472:474]),
    ok(lambda i: i.entry(0, num(i.get('fsd'), 468))[27] == 13),                 # a stream directory, file type 13
    *tags('fe:/'),
]
