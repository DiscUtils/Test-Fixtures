# The record's offset 31 is the last bitmap byte only when numOfBytes is 8, a partition of 64 blocks: magneto-optical, 100
# blocks of 4096 bytes gives one (chosen; hd media gives 160 at least). numOfBits - 3 = 61
CASE = 'UDF-SPACE-013'; ROUTE = 1
HOST = r'''
$MKUDFFS --media-type=mo --blocksize=4096 --space=unallocbitmap --new-file img.img 100
# freeSpaceTable[0] - 3 is relative to the base: written here, with the check that the three blocks are free
python3 -I - <<'PY'
d = bytearray(open('img.img', 'rb').read())
B = 4096
def le(o, n=4): return int.from_bytes(d[o:o + n], 'little')
a = next(x * B for x in (256, 512, len(d) // B - 257, len(d) // B - 1) if 0 <= x < len(d) // B and le(x * B, 2) == 2)
def vds(t): return next(o for o in ((le(a + 20) + n) * B for n in range(16)) if le(o, 2) == t)
s = (le(vds(5) + 188) + le(vds(5) + 68)) * B
assert le(s, 2) == 264 and le(s + 16) == 64 and d[s + 31] == 0xFF, 'base bitmap differs from the record'
v = le(vds(6) + 436) * B
while le(v + B, 2) == 9: v += B
d[v + 80:v + 84] = (le(v + 80) - 3).to_bytes(4, 'little')
c = 0
for x in d[v + 16:v + 16 + le(v + 10, 2)]:
    c ^= x << 8
    for _ in range(8):
        c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
d[v + 8:v + 10] = c.to_bytes(2, 'little')
d[v + 4] = (sum(d[v:v + 4]) + sum(d[v + 5:v + 16])) & 0xFF
open('img.img', 'wb').write(d)
PY
'''
EDITS = [
    {'structure': 'spaceBitmapDesc', 'field': 'numOfBits', 'offset': 16, 'size': 4, 'value': 61, 'at': 'space:unalloc_bitmap'},
    {'structure': 'spaceBitmapDesc', 'field': 'bitmap last byte', 'offset': 31, 'size': 1, 'value': 31, 'at': 'space:unalloc_bitmap'},
    {'structure': 'partitionDesc, main', 'field': 'partitionLength', 'offset': 192, 'size': 4, 'value': 61, 'at': 'main:pd'},
    {'structure': 'partitionDesc, reserve', 'field': 'partitionLength', 'offset': 192, 'size': 4, 'value': 61, 'at': 'reserve:pd'},
    {'structure': 'logicalVolIntegrityDesc', 'field': 'sizeTable[0]', 'offset': 84, 'size': 4, 'value': 61, 'at': 'lvid'},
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
    ('sbd', 0, 2, 264),
    ('sbd', 16, 4, 61),
    ('sbd', 20, 4, 8),
    ('sbd', 31, 1, 0x1F),
    ('pd', 192, 4, lambda i: num(i.get('sbd'), 16)),       # partition length = numOfBits
    ('pd', 192, 4, 61), ('rvds:5', 192, 4, 61), ('lvid', 84, 4, 61),
    ('lvid', 80, 4, lambda i: sum(i.get('sbd')[24 + n // 8] >> (n % 8) & 1 for n in range(61))),
    *tags('pd'), *tags('rvds:5'), *tags('lvid'),
    ('pd', 68, 4, 0),
    *tags('sbd'),
]
