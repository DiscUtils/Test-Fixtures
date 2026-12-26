CASE = 'UDF-VRS-005'; ROUTE = 0
HOST = r'''
$MKUDFFS --new-file --blocksize=2048 --media-type=hd --udfrev=0x0102 img.img 1024   # base UDF-VRS-002
'''
EDITS = [
    {'structure': 'volume structure descriptor, VRS slot 0', 'field': 'structType', 'offset': 0, 'size': 1, 'value': 1, 'at': 'vrs:0'},
    {'structure': 'volume structure descriptor, VRS slot 0', 'field': 'stdIdent', 'offset': 1, 'size': 5, 'value': b'CD001', 'at': 'vrs:0'},
    {'structure': 'volume structure descriptor, VRS slot 1', 'field': 'structType', 'offset': 0, 'size': 1, 'value': 0xFF, 'at': 'vrs:1'},
    {'structure': 'volume structure descriptor, VRS slot 1', 'field': 'stdIdent', 'offset': 1, 'size': 5, 'value': b'CD001', 'at': 'vrs:1'},
    {'structure': 'volume structure descriptor, VRS slot 2', 'field': 'stdIdent', 'offset': 1, 'size': 5, 'value': b'BEA01', 'at': 'vrs:2'},
    {'structure': 'volume structure descriptor, VRS slot 3', 'field': 'stdIdent', 'offset': 1, 'size': 5, 'value': b'NSR02', 'at': 'vrs:3'},
    {'structure': 'volume structure descriptor, VRS slot 3', 'field': 'structVersion', 'offset': 6, 'size': 1, 'value': 1, 'at': 'vrs:3'},
    {'structure': 'volume structure descriptor, VRS slot 4', 'field': 'stdIdent', 'offset': 1, 'size': 5, 'value': b'TEA01', 'at': 'vrs:4'},
    {'structure': 'volume structure descriptor, VRS slot 4', 'field': 'structVersion', 'offset': 6, 'size': 1, 'value': 1, 'at': 'vrs:4'},
]
CHECKSUM = 'none'

def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def le(b, o, n):
    return int.from_bytes(b[o:o + n], 'little')
def cksum(b):
    return (sum(b[:4]) + sum(b[5:16])) & 0xFF
def tag_good(b):
    return cksum(b) == b[4] and le(b, 8, 2) == crc(b[16:16 + le(b, 10, 2)])
def tags(loc):      # tag checksum and descriptor CRC
    return [(loc, 4, 1, lambda i: cksum(i.get(loc))),
            (loc, 8, 2, lambda i: crc(i.get(loc)[16:16 + le(i.get(loc), 10, 2)]))]
def vsd(slot, kind, ident):
    o = 32768 + 2048 * slot
    return ('avdp', 0, 2, lambda i: 2 if i.d[o:o + 7] == bytes([kind]) + ident + b'\x01' else 0xFFFF)
CHECKS = [
    vsd(0, 1, b'CD001'), vsd(1, 255, b'CD001'), vsd(2, 0, b'BEA01'), vsd(3, 0, b'NSR02'), vsd(4, 0, b'TEA01'),
    ('avdp', 20, 4, 96), ('pvd', 0, 2, 1),
    ('avdp', 0, 2, lambda i: 2 if i.bs == 2048 and i.nblocks >= 770 else 0xFFFF),
]
