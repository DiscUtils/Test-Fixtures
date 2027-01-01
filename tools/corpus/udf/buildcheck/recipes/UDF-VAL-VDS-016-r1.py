CASE = 'UDF-VAL-VDS-016'; ROUTE = 1
# base: 2048-byte blocks, 4096 blocks; main extent in the anchor at 256 shortened to 5 blocks
HOST = r'''
$MKUDFFS --blocksize=2048 --new-file img.img 4096
'''
EDITS = [
    {'structure': 'anchorVolDescPtr', 'field': 'mainVolDescSeqExt.extentLength', 'offset': 16, 'size': 4, 'value': 0x2800, 'at': 'anchor:256'},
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
    ('seq:0', 0, 2, 1),
    ('seq:1', 0, 2, 6),
    ('seq:2', 0, 2, 5),
    ('seq:3', 0, 2, 7),
    ('seq:4', 0, 2, 4),
    ('avdp', 16, 4, 10240),
    ('avdp', 0, 2, lambda i: 2 if i.block(101)[:2] == b'\x08\x00' else 0),
    ('avdp:N-256', 16, 4, 32768),
    ('avdp:N', 16, 4, 32768),
    ('avdp', 24, 8, lambda i: i.get('avdp:N')[24:32]),
]
CHECKS += sums('avdp')
