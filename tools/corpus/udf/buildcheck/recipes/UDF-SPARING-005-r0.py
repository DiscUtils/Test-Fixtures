CASE = 'UDF-SPARING-005'; ROUTE = 0
# base UDF-SPARING-001 (the HOST of its route 0 recipe)
# the two values of the record: img 56, v the block size
def le(b, o=0, n=4):
    return int.from_bytes(b[o:o + n], 'little')
def crc16(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c
def good(b):
    """tag checksum and descriptor CRC of the descriptor at b[0] are right"""
    n = le(b, 10, 2)
    return (sum(b[:4]) + sum(b[5:16])) & 0xFF == b[4] and 16 + n <= len(b) and crc16(b[16:16 + n]) == le(b, 8, 2)
# a claim no single field holds: expected 2 (the anchor's tag) when true, 0 when false
def ok(cond, img=''):
    return (img + 'avdp', 0, 2, lambda i: 2 if cond(i) else 0)
def sealed(loc, at=0, img=''):
    return ok(lambda i: good(i.get(loc)[at:]), img)
HOST = r'''
truncate -s 8M img.img; $MKUDFFS --media-type=cdrw --udfrev=0x0150 img.img
cp img.img v.img
'''
EDITS = [
    {'structure': 'sparablePartitionMap 0 of the logical volume descriptor', 'field': 'sizeSparingTable', 'offset': 484, 'size': 4, 'value': 56, 'at': 'both:lvd'},
    {'structure': 'sparablePartitionMap 0 of the logical volume descriptor', 'field': 'sizeSparingTable', 'offset': 484, 'size': 4, 'value': 2048, 'at': 'both:lvd', 'image': 'v'},
]
CHECKSUM = 'recompute'
CHECKS = [('lvd', 212, 4, 2048), ('pmap:0', 44, 4, 56), ('rvds:6', 484, 4, 56), ('v!pmap:0', 44, 4, 2048), ('v!rvds:6', 484, 4, 2048),
          ('st:0', 48, 2, 32), ('v!st:0', 48, 2, 32), sealed('lvd'), sealed('rvds:6'), sealed('lvd', 0, 'v!'), sealed('rvds:6', 0, 'v!')]
