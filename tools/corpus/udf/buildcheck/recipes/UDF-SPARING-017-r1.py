# variant B: same base. P (smallest power of two above 32 not dividing partitionLength) depends on the base: HOST writes
# it; the edit rewrites LVD tag identifier 6 only so that CRC and checksum are recomputed
CASE = 'UDF-SPARING-017'; ROUTE = 1
HOST = r'''
truncate -s 16M img.img; $MKUDFFS --blocksize=2048 --spartable=2 --packetlen=32 --udfrev=0x0201 img.img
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
n = num(seq()[5][0] * bs + 192)
p = 64
while n % p == 0:
    p *= 2
if p > 32768:
    sys.exit("no such packet length in 16 bits")
put(seq()[6][0] * bs + 480, p, 2)
retag(seq()[6][0] * bs)      # or the editor does not find it
EOF
'''
EDITS = [
    {'structure': 'sparablePartitionMap 0', 'field': 'descTag.tagIdent (unchanged; packetLength written by HOST)', 'offset': 0, 'size': 2, 'value': 6, 'at': 'main:lvd'},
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
    ('pmap:0', 40, 2, lambda i: next(p for p in (64, 128, 256, 512, 1024, 2048, 4096, 8192, 16384, 32768)
                                     if num(i.get('pd'), 192) % p)),
    ok(lambda i: num(i.get('pd'), 192) % num(i.pmap(0), 40, 2) != 0),
    *tags('lvd'),
    ('rvds:6', 480, 2, 32),
    ('st:0', 48, 2, 32),
]
