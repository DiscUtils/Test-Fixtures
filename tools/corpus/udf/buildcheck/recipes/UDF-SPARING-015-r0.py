# 8 MiB = 16384 blocks (chosen): N = 16384. HOST appends 32 blocks and copies partition packet 0 there; the edits set
# entry 0 of both tables
CASE = 'UDF-SPARING-015'; ROUTE = 0
HOST = r'''
truncate -s 8M img.img; $MKUDFFS --spartable=2 --packetlen=32 --udfrev=0x0201 img.img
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
wr(16384 * bs, rd(pstart() * bs, 32 * bs))
EOF
'''
EDITS = [
    {'structure': 'sparingEntry 0 of sparing table 0', 'field': 'origLocation', 'offset': 56, 'size': 4, 'value': 0, 'at': 'sparing:0'},
    {'structure': 'sparingEntry 0 of sparing table 0', 'field': 'mappedLocation', 'offset': 60, 'size': 4, 'value': 16384, 'at': 'sparing:0'},
    {'structure': 'sparingEntry 0 of sparing table 1', 'field': 'origLocation', 'offset': 56, 'size': 4, 'value': 0, 'at': 'sparing:1'},
    {'structure': 'sparingEntry 0 of sparing table 1', 'field': 'mappedLocation', 'offset': 60, 'size': 4, 'value': 16384, 'at': 'sparing:1'},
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
    ('st:0', 56, 4, 0), ('st:0', 60, 4, 16384), ('st:1', 56, 4, 0), ('st:1', 60, 4, 16384),
    ('st:0', 64, 4, 0xFFFFFFFF), ('st:1', 64, 4, 0xFFFFFFFF),
    *tags('st:0'), *tags('st:1'),
    ('pmap:0', 40, 2, 32),
    ok(lambda i: i.nblocks == 16416),
    ok(lambda i: i.block(16384, 32) == i.block(num(i.get('pd'), 188), 32)),
    ok(lambda i: i.tag_ok(i.block(16383), 2)),                                  # last anchor at N-1 unchanged
]
