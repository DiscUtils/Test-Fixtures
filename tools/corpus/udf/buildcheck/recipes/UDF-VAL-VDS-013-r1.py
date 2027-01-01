CASE = 'UDF-VAL-VDS-013'; ROUTE = 1
# base: fresh image, 1024 blocks; F = logical block 200 of partition 0 (chosen; HOST stops if not zero)
# the FSD copy is made by HOST with dd
HOST = r'''
$MKUDFFS --new-file img.img 1024
s=$(od -An -tu4 -j $((98*512+188)) -N4 img.img | tr -d ' ')
f=$(od -An -tu4 -j $((97*512+252)) -N4 img.img | tr -d ' ')
test "$(dd if=img.img bs=512 skip=$((s+200)) count=1 2>/dev/null | tr -d '\0' | wc -c)" = 0
dd if=img.img of=img.img bs=512 skip=$((s+f)) seek=$((s+200)) count=1 conv=notrunc 2>/dev/null
'''
EDITS = [
    {'structure': 'fileSetDesc', 'field': 'fileSetDesc.descTag.tagLocation', 'offset': 12, 'size': 4, 'value': 0xC8, 'at': 'lb:0:200'},
    {'structure': 'logicalVolDesc', 'field': 'logicalVolContentsUse.extLocation.logicalBlockNum', 'offset': 252, 'size': 4, 'value': 0xC8, 'at': 'main:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'logicalVolContentsUse.extLength', 'offset': 248, 'size': 4, 'value': 0x0, 'at': 'main:lvd'},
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
    ('lvd', 252, 4, 200),
    ('lvd', 256, 2, 0),
    ('lvd', 248, 4, 0),
    ('fsd', 0, 2, 256),
    ('fsd', 12, 4, 200),
    ('rvds:6', 252, 4, ('ne', 200)),
    ('sbd', 49, 1, ('mask', 1, 1)),
]
CHECKS += sums('lvd')
CHECKS += sums('fsd')
