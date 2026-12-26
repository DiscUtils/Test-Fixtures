# 32768 blocks (chosen). Main and reserve. HOST copies the PD over the terminating descriptor
CASE = 'UDF-PMAP-006'; ROUTE = 0
HOST = r'''
$MKUDFFS --media-type=hd --spartable --packetlen=32 --new-file img.img 32768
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
for res in (False, True):
    s = seq(res)
    pd, td = s[5][0], s[8][0]
    wr(td * bs, rd(pd * bs, bs))
    put(td * bs + 12, td)
    retag(td * bs)
EOF
'''
EDITS = [
    {'structure': 'partitionDesc', 'field': 'partitionNumber', 'offset': 22, 'size': 2, 'value': 1, 'at': 'main:pd:1'},
    {'structure': 'logicalVolDesc', 'field': 'mapTableLength', 'offset': 264, 'size': 4, 'value': 70, 'at': 'main:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'numPartitionMaps', 'offset': 268, 'size': 4, 'value': 2, 'at': 'main:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'descCRCLength', 'offset': 10, 'size': 2, 'value': 494, 'at': 'main:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'genericPartitionMap1 (map 1)', 'offset': 504, 'size': 6, 'value': b'\x01\x06\x01\x00\x01\x00', 'at': 'main:lvd'},
    {'structure': 'partitionDesc', 'field': 'partitionNumber', 'offset': 22, 'size': 2, 'value': 1, 'at': 'reserve:pd:1'},
    {'structure': 'logicalVolDesc', 'field': 'mapTableLength', 'offset': 264, 'size': 4, 'value': 70, 'at': 'reserve:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'numPartitionMaps', 'offset': 268, 'size': 4, 'value': 2, 'at': 'reserve:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'descCRCLength', 'offset': 10, 'size': 2, 'value': 494, 'at': 'reserve:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'genericPartitionMap1 (map 1)', 'offset': 504, 'size': 6, 'value': b'\x01\x06\x01\x00\x01\x00', 'at': 'reserve:lvd'},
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
    ('lvd', 264, 4, 70), ('lvd', 268, 4, 2), ('lvd', 10, 2, 494),
    ('lvd', 440, 2, bytes([2, 64])), ('lvd', 445, 23, b'*UDF Sparable Partition'), ('lvd', 478, 2, 0),
    ('lvd', 504, 6, bytes([1, 6, 1, 0, 1, 0])),
    *tags('lvd'),
    ('pd', 22, 2, 0),
    ('seq:5', 0, 2, 5), ('seq:5', 22, 2, 1),
    ('seq:5', 12, 4, lambda i: num(i.avdp(), 20) + 5),
    ('seq:5', 16, 4, lambda i: i.get('pd')[16:20]),
    ('seq:5', 188, 8, lambda i: i.get('pd')[188:196]),
    *tags('seq:5'),
    ('rvds:6', 264, 4, 70), ('rvds:6', 268, 4, 2), ('rvds:6', 10, 2, 494),
    ('rvds:6', 440, 2, bytes([2, 64])), ('rvds:6', 445, 23, b'*UDF Sparable Partition'), ('rvds:6', 478, 2, 0),
    ('rvds:6', 504, 6, bytes([1, 6, 1, 0, 1, 0])),
    *tags('rvds:6'),
    ('rvds:5', 22, 2, 0),
    ('rseq:5', 0, 2, 5), ('rseq:5', 22, 2, 1),
    ('rseq:5', 12, 4, lambda i: num(i.avdp(), 28) + 5),
    ('rseq:5', 16, 4, lambda i: i.get('rvds:5')[16:20]),
    ('rseq:5', 188, 8, lambda i: i.get('rvds:5')[188:196]),
    *tags('rseq:5'),
]
