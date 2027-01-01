CASE = 'UDF-VAL-VDS-011'; ROUTE = 0
# base: fresh image, 3072 blocks; second PD at 101, TD moved to 102, second type 1 map
# descCRCLength "old value + 6": the natural LVD length is 430, HOST stops if it is not
HOST = r'''
$MKUDFFS --new-file img.img 3072
dd if=img.img of=img.img bs=512 skip=101 seek=102 count=1 conv=notrunc 2>/dev/null
dd if=img.img of=img.img bs=512 skip=98 seek=101 count=1 conv=notrunc 2>/dev/null
test "$(od -An -tu2 -j $((97*512+10)) -N2 img.img | tr -d ' ')" = 430
'''
EDITS = [
    {'structure': 'terminatingDesc', 'field': 'descTag.tagLocation', 'offset': 12, 'size': 4, 'value': 0x66, 'at': 'sector:102'},
    {'structure': 'partitionDesc', 'field': 'descTag.tagLocation', 'offset': 12, 'size': 4, 'value': 0x65, 'at': 'sector:101'},
    {'structure': 'partitionDesc', 'field': 'volDescSeqNum', 'offset': 16, 'size': 4, 'value': 0x6, 'at': 'sector:101'},
    {'structure': 'partitionDesc', 'field': 'partitionNumber', 'offset': 22, 'size': 2, 'value': 0x1, 'at': 'sector:101'},
    {'structure': 'logicalVolDesc', 'field': 'mapTableLength', 'offset': 264, 'size': 4, 'value': 0xC, 'at': 'main:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'numPartitionMaps', 'offset': 268, 'size': 4, 'value': 0x2, 'at': 'main:lvd'},
    {'structure': 'logicalVolDesc', 'field': 'descTag.descCRCLength', 'offset': 10, 'size': 2, 'value': 0x1B4, 'at': 'main:lvd'},
    {'structure': 'genericPartitionMap1', 'field': 'partitionMap1', 'offset': 446, 'size': 6, 'value': b'\x01\x06\x01\x00\x01\x00', 'at': 'main:lvd'},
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
    ('seq:6', 0, 2, 8),
    ('seq:6', 12, 4, 102),
    ('seq:5', 0, 2, 5),
    ('seq:5', 12, 4, 101),
    ('seq:2', 0, 2, 5),
    ('seq:2', 22, 2, 0),
    ('seq:5', 22, 2, 1),
    ('seq:5', 16, 4, 6),
    ('seq:5', 188, 8, lambda i: i.get('seq:2')[188:196]),
    ('lvd', 264, 4, 12),
    ('lvd', 268, 4, 2),
    ('lvd', 10, 2, 436),
    ('pmap:0', 0, 6, bytes.fromhex('010601000000')),
    ('pmap:1', 0, 6, bytes.fromhex('010601000100')),
]
CHECKS += sums('seq:5')
CHECKS += sums('seq:6')
CHECKS += sums('lvd')
