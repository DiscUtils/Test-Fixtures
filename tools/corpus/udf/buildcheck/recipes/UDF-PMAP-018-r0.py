# 4 MiB (chosen), main sequence only (the record names no reserve edit). HOST copies the PD over the terminator
CASE = 'UDF-PMAP-018'; ROUTE = 0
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
for res in (False,):
    s = seq(res)
    pd, td = s[5][0], s[8][0]
    wr(td * bs, rd(pd * bs, bs))
    put(td * bs + 12, td)
    retag(td * bs)
EOF
'''
EDITS = [
    {'structure': 'partitionDesc', 'field': 'partitionNumber', 'offset': 22, 'size': 2, 'value': 1, 'at': 'main:pd:1'},
    {'structure': 'logicalVolDesc', 'field': 'mapTableLength', 'offset': 264, 'size': 4, 'value': 12, 'at': 'main:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'numPartitionMaps', 'offset': 268, 'size': 4, 'value': 2, 'at': 'main:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'genericPartitionMap1 (map 1)', 'offset': 446, 'size': 6, 'value': b'\x01\x06\x01\x00\x01\x00', 'at': 'main:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'logicalVolumeContentsUse.partitionReferenceNum', 'offset': 256, 'size': 2, 'value': 1, 'at': 'main:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'descCRCLength', 'offset': 10, 'size': 2, 'value': 436, 'at': 'main:lvd'},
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
    ('lvd', 264, 4, 12), ('lvd', 268, 4, 2), ('lvd', 10, 2, 436), ('lvd', 256, 2, 1),
    ('pmap:0', 0, 6, bytes([1, 6, 1, 0, 0, 0])), ('pmap:1', 0, 6, bytes([1, 6, 1, 0, 1, 0])),
    *tags('lvd'),
    ('seq:5', 0, 2, 5), ('seq:5', 22, 2, 1),
    ('seq:5', 16, 4, lambda i: num(i.get('pd'), 16)),
    ('seq:5', 188, 8, lambda i: i.get('pd')[188:196]),
    *tags('seq:5'),
    ('pd', 22, 2, 0),
    # the FSD block (reference 1 resolves to the same sector) holds the file set descriptor
    ok(lambda i: i.tag_ok(i.block(num(i.get('pd'), 188) + num(i.get('lvd'), 252)), 256)),
]
