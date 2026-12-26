CASE = 'UDF-ANCHOR-026'; ROUTE = 0
HOST = r'''
$MKUDFFS --new-file --blocksize=2048 img.img 4096
'''
EDITS = [
    {'structure': 'anchorVolDescPtr at sector 256', 'field': 'mainVolDescSeqExt.extLocation', 'offset': 20, 'size': 4, 'value': 8, 'at': 'anchor:256'},
    {'structure': 'anchorVolDescPtr at sector N-256', 'field': 'mainVolDescSeqExt.extLocation', 'offset': 20, 'size': 4, 'value': 8, 'at': 'anchor:3839'},
    {'structure': 'anchorVolDescPtr at sector N-1', 'field': 'mainVolDescSeqExt.extLocation', 'offset': 20, 'size': 4, 'value': 8, 'at': 'anchor:4095'},
]
CHECKSUM = 'recompute'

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
CHECKS = []
for a in ('avdp:256', 'avdp:N-256', 'avdp:N'):
    CHECKS += [(a, 0, 2, 2)] + tags(a) + [(a, 16, 4, 32768), (a, 20, 4, 8), (a, 24, 4, 32768), (a, 28, 4, 3936)]
CHECKS += [('avdp', 0, 2, lambda i: 2 if not any(i.block(8)) else 0xFFFF),
           ('rseq:0', 0, 2, 1), ('rseq:1', 0, 2, 6), ('rseq:2', 0, 2, 5), ('rseq:5', 0, 2, 8)]
CHECKS += tags('rseq:0') + tags('rseq:1') + tags('rseq:2')
