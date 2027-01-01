CASE = 'UDF-VAL-VDS-014'; ROUTE = 0
# base: fresh image, 1024 blocks; 127 bytes, id 8; main LVD only
HOST = r'''
$MKUDFFS --new-file img.img 1024
'''
EDITS = [
    {'structure': 'logicalVolDesc', 'field': 'logicalVolIdent', 'offset': 84, 'size': 128, 'value': b'\x08AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA\x7f', 'at': 'main:lvd'},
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
    ('lvd', 84, 128, b'\x08AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA\x7f'),
    ('rvds:6', 84, 128, ('ne', 89361431106437118881458262011494872251690185304347194064381221408830044881870500209197152100369554900204468373189747464093562009773710468748359361584726337868544242365761105962255009590386577116670535260342500569834528027604364591051294124342062558914686336882886418166150247100239993782045148788239982739720)),
    ('lvd', 20, 64, lambda i: i.get('rvds:6')[20:84]),
]
CHECKS += sums('lvd')
