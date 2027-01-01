CASE = 'UDF-DMG-ANCHOR-006'; ROUTE = 0
HOST = r'''
$MKUDFFS --new-file --blocksize=2048 img.img 4096
python3 -I -c "d = open('img.img', 'rb').read(); assert not any(d[32 * 2048:38 * 2048]), 'blocks 32..37 not zero'"
dd if=img.img of=img.img bs=2048 skip=96 seek=32 count=6 conv=notrunc status=none
'''
EDITS = [
    {'structure': 'primaryVolDesc copy at block 32', 'field': 'descTag.tagLocation', 'offset': 12, 'size': 4, 'value': 32, 'at': 'sector:32'},
    {'structure': 'primaryVolDesc copy at block 32', 'field': 'volIdent', 'offset': 24, 'size': 32, 'value': b'\x08ALTVDS' + bytes(24) + b'\x07', 'at': 'sector:32'},
    {'structure': 'logicalVolDesc copy at block 33', 'field': 'descTag.tagLocation', 'offset': 12, 'size': 4, 'value': 33, 'at': 'sector:33'},
    {'structure': 'partitionDesc copy at block 34', 'field': 'descTag.tagLocation', 'offset': 12, 'size': 4, 'value': 34, 'at': 'sector:34'},
    {'structure': 'unallocSpaceDesc copy at block 35', 'field': 'descTag.tagLocation', 'offset': 12, 'size': 4, 'value': 35, 'at': 'sector:35'},
    {'structure': 'impUseVolDesc copy at block 36', 'field': 'descTag.tagLocation', 'offset': 12, 'size': 4, 'value': 36, 'at': 'sector:36'},
    {'structure': 'terminatingDesc copy at block 37', 'field': 'descTag.tagLocation', 'offset': 12, 'size': 4, 'value': 37, 'at': 'sector:37'},
    {'structure': 'anchorVolDescPtr at sector N-256', 'field': 'mainVolDescSeqExt.extLocation', 'offset': 20, 'size': 4, 'value': 32, 'at': 'anchor:3839'},
    {'structure': 'anchorVolDescPtr at sector N-1', 'field': 'mainVolDescSeqExt.extLocation', 'offset': 20, 'size': 4, 'value': 32, 'at': 'anchor:4095'},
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
def holds(c):
    return ('avdp', 0, 2, lambda i: 2 if c(i) else 0xFFFF)
CHECKS = []
for k, t in enumerate((1, 6, 5, 7, 4, 8)):
    CHECKS += [holds(lambda i, k=k, t=t: le(i.block(32 + k), 0, 2) == t and le(i.block(32 + k), 12, 4) == 32 + k),
               holds(lambda i, k=k: tag_good(i.block(32 + k))),
               holds(lambda i, k=k, t=t: le(i.block(96 + k), 0, 2) == t and le(i.block(96 + k), 12, 4) == 96 + k)]
    if not (True and k == 0):
        CHECKS.append(holds(lambda i, k=k: i.block(32 + k)[16:] == i.block(96 + k)[16:]))
CHECKS.append(holds(lambda i: not any(i.block(38, 10))))
for a in ('avdp:256', 'avdp:N-256', 'avdp:N'):
    CHECKS += tags(a) + [(a, 16, 4, 32768), (a, 24, 4, 32768), (a, 28, 4, 3936)]
VOL = b'\x08ALTVDS' + bytes(24) + b'\x07'
CHECKS += [('avdp:256', 20, 4, 96), ('avdp:N-256', 20, 4, 32), ('avdp:N', 20, 4, 32),
           holds(lambda i: i.block(32)[24:56] == VOL), holds(lambda i: i.block(96)[24:56] != VOL)]
