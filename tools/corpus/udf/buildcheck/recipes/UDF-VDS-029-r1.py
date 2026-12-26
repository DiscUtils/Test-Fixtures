CASE = 'UDF-VDS-029'; ROUTE = 1
# base: fresh image, 3072 blocks; copy of the PD at 101 with a higher sequence number
# partitionLength "half of the base length": written by HOST as raw bytes at descriptor offset 192 (value known only at run time);
# the editor call on sector:101 recomputes the CRC over it
HOST = r'''
$MKUDFFS --new-file img.img 3072
dd if=img.img of=img.img bs=512 skip=101 seek=102 count=1 conv=notrunc 2>/dev/null
dd if=img.img of=img.img bs=512 skip=98 seek=101 count=1 conv=notrunc 2>/dev/null
len=$(od -An -tu4 -j $((98*512+192)) -N4 img.img | tr -d ' '); h=$((len/2))
printf "$(printf '\\%03o\\%03o\\%03o\\%03o' $((h&255)) $((h>>8&255)) $((h>>16&255)) $((h>>24&255)))" | dd of=img.img bs=1 seek=$((101*512+192)) conv=notrunc 2>/dev/null
'''
EDITS = [
    {'structure': 'terminatingDesc', 'field': 'descTag.tagLocation', 'offset': 12, 'size': 4, 'value': 0x66, 'at': 'sector:102'},
    {'structure': 'partitionDesc', 'field': 'descTag.tagLocation', 'offset': 12, 'size': 4, 'value': 0x65, 'at': 'sector:101'},
    {'structure': 'partitionDesc', 'field': 'volDescSeqNum', 'offset': 16, 'size': 4, 'value': 0x6, 'at': 'sector:101'},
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
    ('seq:2', 16, 4, 3),
    ('seq:5', 16, 4, 6),
    ('seq:5', 22, 2, lambda i: num(i.get('seq:2')[22:24])),
    ('seq:5', 192, 4, lambda i: num(i.get('seq:2')[192:196]) // 2),
    ('seq:2', 192, 4, lambda i: num(i.get('rvds:5')[192:196])),
]
CHECKS += sums('seq:5')
CHECKS += sums('seq:6')
