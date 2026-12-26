CASE = 'UDF-VDS-037'; ROUTE = 3
# base: fresh image, 1024 blocks; F = block 200 (chosen; HOST stops unless blocks 200-201 are zero)
# the LVID copy is made by HOST with dd
HOST = r'''
$MKUDFFS --new-file img.img 1024
l=$(od -An -tu4 -j $((97*512+436)) -N4 img.img | tr -d ' ')
test "$(dd if=img.img bs=512 skip=200 count=2 2>/dev/null | tr -d '\0' | wc -c)" = 0
dd if=img.img of=img.img bs=512 skip=$l seek=200 count=1 conv=notrunc 2>/dev/null
'''
EDITS = [
    {'structure': 'logicalVolIntegrityDesc', 'field': 'descTag.tagLocation', 'offset': 12, 'size': 4, 'value': 0xC8, 'at': 'sector:200'},
    {'structure': 'logicalVolDesc', 'field': 'integritySeqExt.extLocation', 'offset': 436, 'size': 4, 'value': 0xC8, 'at': 'main:lvd'},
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
    ('lvd', 436, 4, 200),
    ('lvd', 432, 4, 8192),
    ('lvid', 0, 2, 9),
    ('lvid', 12, 4, 200),
    ('lvd', 436, 4, lambda i: 200 if i.block(201)[:2] != b'\x09\x00' else 0),
    ('rvds:6', 436, 4, ('ne', 200)),
    ('pd', 184, 4, 4),
]
CHECKS += sums('lvd')
CHECKS += sums('lvid')
