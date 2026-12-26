# 4 MiB = 8192 blocks (chosen). img: partitionLength 0. b: to the last block, 8192 - start, written by HOST (depends on
# the base); its edit rewrites tag identifier 5 only so that CRC and checksum are recomputed
CASE = 'UDF-PMAP-024'; ROUTE = 0
MOUNTALL = True      # breakcheck.py mounts every image, not only img.img
HOST = r'''
truncate -s 4M img.img; $MKUDFFS img.img; cp img.img b.img
python3 -I - b.img <<'EOF'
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
for res in (False, True):
    pd = seq(res)[5][0] * bs
    put(pd + 192, 8192 - num(pd + 188))
    retag(pd)      # or the editor does not find it
EOF
'''
EDITS = [
    {'structure': 'partitionDesc', 'field': 'partitionLength', 'offset': 192, 'size': 4, 'value': 0, 'at': 'main:pd'},
    {'structure': 'partitionDesc', 'field': 'partitionLength', 'offset': 192, 'size': 4, 'value': 0, 'at': 'reserve:pd'},
    {'structure': 'partitionDesc', 'field': 'descTag.tagIdent (unchanged; partitionLength written by HOST)', 'offset': 0, 'size': 2, 'value': 5, 'at': 'main:pd', 'image': 'b'},
    {'structure': 'partitionDesc', 'field': 'descTag.tagIdent (unchanged; partitionLength written by HOST)', 'offset': 0, 'size': 2, 'value': 5, 'at': 'reserve:pd', 'image': 'b'},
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
    ('pd', 192, 4, 0), ('rvds:5', 192, 4, 0),
    *tags('pd'), *tags('rvds:5'),
    ('b!pd', 192, 4, lambda i: 8192 - num(i.get('b!pd'), 188)),
    ('b!rvds:5', 192, 4, lambda i: 8192 - num(i.get('b!pd'), 188)),
    *tags('b!pd'), *tags('b!rvds:5'),
]
