CASE = 'UDF-ANCHOR-017'; ROUTE = 0
HOST = r'''
$MKUDFFS --new-file --blocksize=2048 img.img 4096
'''
EDITS = [
    {'structure': 'anchorVolDescPtr at sector 256', 'field': 'whole descriptor', 'offset': 0, 'size': 512, 'value': bytes(512), 'at': 'anchor:256'},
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
def holds(c):     # block 256 holds no anchor, so the constant is read from the last block's
    return ('avdp:N', 0, 2, lambda i: 2 if c(i) else 0xFFFF)
CHECKS = [holds(lambda i: i.bs == 2048 and not any(i.block(256)))]
for a in ('avdp:N-256', 'avdp:N'):
    CHECKS += [(a, 0, 2, 2), (a, 16, 4, 32768), (a, 20, 4, 96), (a, 24, 4, 32768), (a, 28, 4, 3936)] + tags(a)
CHECKS += [('avdp:N-256', 12, 4, 3839), ('avdp:N', 12, 4, 4095)]
