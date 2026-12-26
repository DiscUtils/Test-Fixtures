# base UDF-VRS-002 with revision 0x0102 (of the variants 1.02 and 1.50)
CASE = 'UDF-VRS-003'; ROUTE = 0
HOST = r'''
$MKUDFFS --new-file --blocksize=2048 --media-type=hd --udfrev=0x0102 img.img 1024
'''
EDITS = [
    {'structure': 'NSRDesc NSR02 (VRS slot 1)', 'field': 'stdIdent', 'offset': 1, 'size': 5, 'value': b'NSR03', 'at': 'vrs:1'},
]
CHECKSUM = 'none'

def crc(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def le(b, o, n=4):
    return int.from_bytes(b[o:o + n], 'little')
def tagged(loc, base=0):
    """tag CRC and checksum of the descriptor at byte `base` of the locator's structure are right"""
    def sub(i):
        return i.get(loc)[base:]
    return [(loc, base + 8, 2, lambda i: crc(sub(i)[16:16 + le(sub(i), 10, 2)])),
            (loc, base + 4, 1, lambda i: (sum(sub(i)[:4]) + sum(sub(i)[5:16])) & 0xFF)]
def holds(cond):
    # a claim no single field holds: the anchor's tag identifier 2 when true, 0xFFFF expected when false
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0xFFFF)
CHECKS = [
    holds(lambda i: i.d[32768:32775] == b'\x00BEA01\x01'),
    holds(lambda i: i.d[34816:34823] == b'\x00NSR03\x01'),
    holds(lambda i: i.d[36864:36871] == b'\x00TEA01\x01'),
]
CHECKS += [('pd', 25, 6, b'+NSR02'), ('lvd', 240, 2, 0x0102)]
