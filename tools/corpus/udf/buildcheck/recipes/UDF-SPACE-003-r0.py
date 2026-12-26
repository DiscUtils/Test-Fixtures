CASE = 'UDF-SPACE-003'; ROUTE = 0
# Base: UDF-SPACE-001 recipe HOST. Main sequence's partition descriptor only, as the record names it.
# Y = 100 (partition block, free in a fresh image); X is the table block of a second image of the same size built as
# UDF-SPACE-002, copied in HOST with its tag location set to Y. The bitmap bit of Y stays (not named by the record).
def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')
def crc16(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def sealed(b):
    """tag checksum and descriptor CRC of the descriptor at b[0] are right"""
    n = le(b, 10, 2)
    return (sum(b[:4]) + sum(b[5:16])) & 0xFF == b[4] and 16 + n <= len(b) and crc16(b[16:16 + n]) == le(b, 8, 2)
# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def ok(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0)
def good(loc):
    return ok(lambda i: sealed(i.get(loc)))
def pst(i):
    return le(i.get('pd'), 188)
def pb(i, n):
    """block n of the (type 1) partition"""
    return i.block(pst(i) + n)
def seq(i, reserve=False):
    """[(block, descriptor)] of a volume descriptor sequence, up to the terminator"""
    a, out = i.avdp(), []
    n = le(a, 28 if reserve else 20)
    while len(out) < 16:
        b = i.block(n)
        out.append((n, b))
        if le(b, 0, 2) in (0, 8):
            break
        n += 1
    return out
HOST = r'''
truncate -s 16M img.img; $MKUDFFS --media-type=hd --space=unallocbitmap img.img
truncate -s 16M tab.img; $MKUDFFS --media-type=hd --space=unalloctable tab.img
python3 -I - <<'EOF'
def le(d, o, n=4):
    return int.from_bytes(d[o:o + n], 'little')
def pdesc(d):
    n = le(d, 256 * 512 + 20)
    return next(k * 512 for k in range(n, n + 16) if le(d, k * 512, 2) == 5)
def crc16(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
t = open('tab.img', 'rb').read()
x = le(t, pdesc(t) + 188) + le(t, pdesc(t) + 60)
b = bytearray(t[x * 512:(x + 1) * 512])
Y = 100
b[12:16] = Y.to_bytes(4, 'little')
b[8:10] = crc16(b[16:16 + le(b, 10, 2)]).to_bytes(2, 'little')
b[4] = (sum(b[:4]) + sum(b[5:16])) & 255
with open('img.img', 'r+b') as f:
    d = f.read()
    f.seek((le(d, pdesc(d) + 188) + Y) * 512); f.write(b)
EOF
rm tab.img
'''
EDITS = [
    {'structure': 'partitionDesc of partition 0 (main sequence)', 'field': 'phd.unallocSpaceTable.extLength', 'offset': 56, 'size': 4,
     'value': 512, 'at': 'main:pd'},
    {'structure': 'partitionDesc of partition 0 (main sequence)', 'field': 'phd.unallocSpaceTable.extPosition', 'offset': 60, 'size': 4,
     'value': 100, 'at': 'main:pd'},
]
CHECKSUM = 'recompute'
CHECKS = [
    ('pd', 56, 4, 512), ('pd', 60, 4, 100), ('pd', 64, 4, ('ne', 0)), good('vds:5'), ('sbd', 0, 2, 264),
    ok(lambda i: le(pb(i, 100), 0, 2) == 263 and le(pb(i, 100), 12) == 100 and sealed(pb(i, 100))),
    ok(lambda i: le(pb(i, 100), 36) >= 8 and le(pb(i, 100), 40) >> 30 == 1),
    ok(lambda i: i.bs == 512 and i.get('sbd')[24 + 100 // 8] >> (100 % 8) & 1),
]
