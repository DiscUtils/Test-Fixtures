# 4 MiB (chosen). HOST moves the 46 implementation-use bytes from LVID byte 88 to 80 (depends on the base); the edits set
# numOfPartitions and descCRCLength (base 118 - 8) and recompute
CASE = 'UDF-SPACE-025'; ROUTE = 0
HOST = r'''
truncate -s 4M img.img; $MKUDFFS img.img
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
ln, loc = num(seq()[6][0] * bs + 432), num(seq()[6][0] * bs + 436)
o = loc * bs
if num(o, 2) != 9 or num(o + 72) != 1 or num(o + 76) != 46 or num(o + 10, 2) != 118:
    sys.exit("the base LVID is not one partition, 46 bytes of implementation use, CRC length 118")
wr(o + 80, rd(o + 88, 46))
retag(o)      # or the editor does not find it
EOF
'''
EDITS = [
    {'structure': 'logicalVolIntegrityDesc', 'field': 'numOfPartitions', 'offset': 72, 'size': 4, 'value': 0, 'at': 'lvid'},
    {'structure': 'logicalVolIntegrityDesc', 'field': 'descCRCLength', 'offset': 10, 'size': 2, 'value': 110, 'at': 'lvid'},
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
    ('lvid', 72, 4, 0),
    ('lvid', 76, 4, 46),
    ('lvid', 10, 2, 110),
    ('lvid', 81, 12, b'*Linux UDFFS'),        # the implementation use now starts at 80
    *tags('lvid'),
    ok(lambda i: any(i.get('sbd')[24:24 + num(i.get('sbd'), 20)])),    # the bitmap holds free bits
]
