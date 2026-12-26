# 4 MiB = 8192 blocks (chosen), then 128 zero blocks appended: partition 1 is blocks 8192..8255 (a choice, outside
# partition 0), its bitmap at its block 0. Main sequence only. HOST does the copies and the base-relative sequence
# number; the edits set the rest and recompute
CASE = 'UDF-SPACE-026'; ROUTE = 0
HOST = r'''
truncate -s 4M img.img; $MKUDFFS img.img
truncate -s $((8320*512)) img.img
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
s = seq()
pd, td = s[5][0], s[8][0]
wr((td + 1) * bs, rd(td * bs, bs))
put((td + 1) * bs + 12, td + 1)
retag((td + 1) * bs)      # or the editor does not find it
wr(td * bs, rd(pd * bs, bs))
top = max(num(b * bs + 16) for t in (1, 5, 6, 7, 4) if t in s for b in s[t])
put(td * bs + 16, top + 1)
put(td * bs + 12, td)
retag(td * bs)
sbd = rd((pstart() + num(pd * bs + 68)) * bs, 24)
wr(8192 * bs, sbd + bytes(bs - 24))
EOF
'''
EDITS = [
    {'structure': 'terminatingDesc at position 6', 'field': 'descTag.tagLocation', 'offset': 12, 'size': 4, 'value': 102, 'at': 'main:td'},
    {'structure': 'partitionDesc', 'field': 'partitionNumber', 'offset': 22, 'size': 2, 'value': 1, 'at': 'main:pd:1'},
    {'structure': 'partitionDesc', 'field': 'partitionStartingLocation', 'offset': 188, 'size': 4, 'value': 8192, 'at': 'main:pd:1'},
    {'structure': 'partitionDesc', 'field': 'partitionLength', 'offset': 192, 'size': 4, 'value': 64, 'at': 'main:pd:1'},
    {'structure': 'partitionDesc', 'field': 'unallocSpaceBitmap.extLength', 'offset': 64, 'size': 4, 'value': 512, 'at': 'main:pd:1'},
    {'structure': 'partitionDesc', 'field': 'unallocSpaceBitmap.extPosition', 'offset': 68, 'size': 4, 'value': 0, 'at': 'main:pd:1'},
    {'structure': 'spaceBitmapDesc of partition 1', 'field': 'descTag.tagLocation', 'offset': 12, 'size': 4, 'value': 0, 'at': 'sector:8192'},
    {'structure': 'spaceBitmapDesc of partition 1', 'field': 'numOfBits', 'offset': 16, 'size': 4, 'value': 64, 'at': 'sector:8192'},
    {'structure': 'spaceBitmapDesc of partition 1', 'field': 'numOfBytes', 'offset': 20, 'size': 4, 'value': 8, 'at': 'sector:8192'},
    {'structure': 'spaceBitmapDesc of partition 1', 'field': 'bitmap (block 0 used)', 'offset': 24, 'size': 8, 'value': b'\xfe\xff\xff\xff\xff\xff\xff\xff', 'at': 'sector:8192'},
    {'structure': 'logicalVolDesc', 'field': 'mapTableLength', 'offset': 264, 'size': 4, 'value': 12, 'at': 'main:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'numPartitionMaps', 'offset': 268, 'size': 4, 'value': 2, 'at': 'main:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'descCRCLength', 'offset': 10, 'size': 2, 'value': 436, 'at': 'main:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'genericPartitionMap1 (map 1)', 'offset': 446, 'size': 6, 'value': b'\x01\x06\x01\x00\x01\x00', 'at': 'main:lvd'},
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
    ('lvd', 264, 4, 12), ('lvd', 268, 4, 2), ('lvd', 10, 2, 436),
    ('pmap:0', 0, 6, bytes([1, 6, 1, 0, 0, 0])), ('pmap:1', 0, 6, bytes([1, 6, 1, 0, 1, 0])),
    *tags('lvd'),
    ('pd', 22, 2, 0),
    ('pd', 64, 4, ('ne', 0)),
    ok(lambda i: num(i.get('pd'), 188) + num(i.get('pd'), 192) <= 8192),      # no overlap
    ('seq:5', 0, 2, 5), ('seq:5', 22, 2, 1), ('seq:5', 188, 4, 8192), ('seq:5', 192, 4, 64),
    ('seq:5', 64, 4, 512), ('seq:5', 68, 4, 0),
    ok(lambda i: num(i.get('seq:5'), 16) > max(num(i.get('seq:%d' % n), 16) for n in range(5))),
    *tags('seq:5'),
    ('seq:6', 0, 2, 8), ('seq:6', 12, 4, 102),
    *tags('seq:6'),
    ok(lambda i: i.tag_ok(i.block(8192), 264) and num(i.block(8192), 12) == 0),
    ok(lambda i: (num(i.block(8192), 16), num(i.block(8192), 20)) == (64, 8)),
    ok(lambda i: not i.block(8192)[24] & 1),
    ('lvid', 72, 4, 1),
]
