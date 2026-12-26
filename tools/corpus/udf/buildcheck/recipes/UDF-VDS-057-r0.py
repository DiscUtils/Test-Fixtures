CASE = 'UDF-VDS-057'; ROUTE = 0
# base: 2048-byte blocks, 4096 blocks; main PD only
HOST = r'''
$MKUDFFS --blocksize=2048 --new-file img.img 4096
python3 -I - <<'PYEOF'
# the record's steps: block 101 (TD) to 102, block 98 (PD) to 101, then the listed edits and both tags
d = bytearray(open('img.img', 'rb').read())
B = 2048
def crc(x):
    c = 0
    for v in x:
        c ^= v << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def le(o, n=4): return int.from_bytes(d[o:o + n], 'little')
def put(o, v, n=4): d[o:o + n] = v.to_bytes(n, 'little')
assert [le(b * B, 2) for b in range(96, 103)] == [1, 6, 5, 7, 4, 8, 0], 'base sequence differs from the record'
d[102 * B:103 * B] = d[101 * B:102 * B]
d[101 * B:102 * B] = d[98 * B:99 * B]
def retag(o):
    put(o + 8, crc(d[o + 16:o + 16 + le(o + 10, 2)]), 2)
    d[o + 4] = (sum(d[o:o + 4]) + sum(d[o + 5:o + 16])) & 0xFF
put(102 * B + 12, 102); retag(102 * B)
o = 101 * B
put(o + 12, 101); put(o + 16, 6); put(o + 22, 5, 2); retag(o)
open('img.img', 'wb').write(d)
PYEOF
'''

def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def num(b):
    return int.from_bytes(b, 'little')
def sums(loc):
    # CRC over descCRCLength bytes and tag checksum, as the record's 'recompute' wants
    what = loc.rpartition('!')[2]     # the check's image is already that of loc
    return [(loc, 8, 2, lambda i: crc(i.get(what)[16:16 + num(i.get(what)[10:12])])),
            (loc, 4, 1, lambda i: (sum(i.get(what)[:4]) + sum(i.get(what)[5:16])) & 0xFF)]
CHECKS = [
    ('avdp', 20, 4, 96),
    ('seq:0', 0, 2, 1), ('seq:1', 0, 2, 6), ('seq:2', 0, 2, 5), ('seq:3', 0, 2, 7), ('seq:4', 0, 2, 4),
    ('seq:5', 0, 2, 5), ('seq:6', 0, 2, 8),
    ('seq:5', 12, 4, 101), ('seq:5', 16, 4, 6), ('seq:5', 22, 2, 5), ('seq:6', 12, 4, 102),
    ('pd', 22, 2, 0),
    ('rvds:5', 22, 2, 0),
    ('pmap:0', 4, 2, 0),
    ('lvd', 268, 4, 1),
]
CHECKS += sums('seq:5') + sums('seq:6')
