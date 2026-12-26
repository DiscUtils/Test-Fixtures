# 8 MiB (chosen). img: variant A, start + 1; b: variant B, sector 200 (between the MVDS and the partition); c: variant C,
# entry 1 = entry 0. Values that depend on the base are written by HOST; their edit rewrites LVD tag identifier 6 only so
# that CRC and checksum are recomputed. Reserve copy left as built
CASE = 'UDF-SPARING-012'; ROUTE = 0
HOST = r'''
truncate -s 8M img.img; $MKUDFFS --spartable=2 --packetlen=32 --udfrev=0x0201 img.img; cp img.img b.img; cp img.img c.img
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
put(seq()[6][0] * bs + 488, pstart() + 1)
retag(seq()[6][0] * bs)      # or the editor does not find it
EOF
python3 -I - c.img <<'EOF'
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
o = seq()[6][0] * bs
put(o + 492, num(o + 488))
retag(o)
EOF
'''
EDITS = [
    {'structure': 'sparablePartitionMap 0', 'field': 'descTag.tagIdent (unchanged; locSparingTable[0] written by HOST)', 'offset': 0, 'size': 2, 'value': 6, 'at': 'main:lvd'},
    {'structure': 'sparablePartitionMap 0', 'field': 'locSparingTable[0]', 'offset': 488, 'size': 4, 'value': 200, 'at': 'main:lvd', 'image': 'b'},
    {'structure': 'sparablePartitionMap 0', 'field': 'descTag.tagIdent (unchanged; locSparingTable[1] written by HOST)', 'offset': 0, 'size': 2, 'value': 6, 'at': 'main:lvd', 'image': 'c'},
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
    ('pmap:0', 40, 2, 32), ('pmap:0', 42, 1, 2),
    ('pmap:0', 48, 4, lambda i: num(i.get('pd'), 188) + 1),
    ok(lambda i: not i.tag_ok(i.block(num(i.get('pd'), 188) + 1))),             # no tag there
    ok(lambda i: num(i.pmap(0), 52) != num(i.pmap(0), 48)),
    *tags('lvd'),
    ('rvds:6', 488, 4, lambda i: i.get('b!rvds:6')[488:492]),                   # reserve copy as built
    ('b!pmap:0', 48, 4, 200),
    ok(lambda i: num(i.get('b!pd'), 188) > 200 and not i.tag_ok(i.block(200))),
    *tags('b!lvd'),
    ('c!pmap:0', 52, 4, lambda i: i.get('c!pmap:0')[48:52]),
    ok(lambda i: i.block(num(i.get('c!pmap:0'), 48))[17:35] == b'*UDF Sparing Table'),     # the one real table
    *tags('c!lvd'),
]
