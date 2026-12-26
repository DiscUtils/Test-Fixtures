CASE = 'UDF-VDS-039'; ROUTE = 0
# base: fresh image, 1024 blocks; main LVD only; serial 0
# natural descCRCLength is 430; HOST stops if not
HOST = r'''
$MKUDFFS --new-file img.img 1024
test "$(od -An -tu2 -j $((97*512+10)) -N2 img.img | tr -d ' ')" = 430
'''
EDITS = [
    {'structure': 'tag', 'field': 'tag.tagSerialNum', 'offset': 6, 'size': 2, 'value': 0x0, 'at': 'main:lvd'},
]
CHECKSUM = 'recompute'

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
    ('seq:1', 0, 2, 6),
    ('lvd', 6, 2, 0),
    ('rvds:6', 6, 2, 1),
    ('lvd', 8, 2, lambda i: num(i.get('rvds:6')[8:10])),
]
CHECKS += sums('lvd')
