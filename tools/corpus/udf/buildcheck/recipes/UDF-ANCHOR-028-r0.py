CASE = 'UDF-ANCHOR-028'; ROUTE = 0
HOST = r'''
$MKUDFFS --new-file --blocksize=2048 img.img 4096
dd if=img.img of=img.img bs=2048 skip=256 seek=1000 count=1 conv=notrunc status=none
'''
EDITS = [
    {'structure': 'anchorVolDescPtr copy at block 1000', 'field': 'descTag.tagLocation', 'offset': 12, 'size': 4, 'value': 1000, 'at': 'sector:1000'},
    {'structure': 'anchorVolDescPtr at sector 256', 'field': 'descTag', 'offset': 0, 'size': 16, 'value': bytes(16), 'at': 'anchor:256'},
    {'structure': 'anchorVolDescPtr at sector N-256', 'field': 'descTag', 'offset': 0, 'size': 16, 'value': bytes(16), 'at': 'anchor:3839'},
    {'structure': 'anchorVolDescPtr at sector N-1', 'field': 'descTag', 'offset': 0, 'size': 16, 'value': bytes(16), 'at': 'anchor:4095'},
]
CHECKSUM = 'recompute'
SESSION = {'img': 744}      # the reader's anchor place is then 744 + 256 = block 1000, the only anchor left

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
def holds(c):
    return ('avdp', 0, 2, lambda i: 2 if c(i) else 0xFFFF)
def free(i):      # block 1000 is marked free in the unallocated space bitmap
    n = 1000 - le(i.get('pd'), 188, 4)
    return i.get('sbd')[24 + n // 8] >> (n % 8) & 1 == 1
CHECKS = [('avdp', 12, 4, 1000), ('avdp', 16, 4, 32768), ('avdp', 20, 4, 96), ('avdp', 24, 4, 32768), ('avdp', 28, 4, 3936),
          holds(free), holds(lambda i: not i.tag_ok(i.block(512), 2))] + tags('avdp')
CHECKS += [holds(lambda i, n=n: not any(i.block(n)[:16])) for n in (256, 3839, 4095)]
