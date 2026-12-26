CASE = 'UDF-ICB-008'; ROUTE = 0
# root ICB: FSD rootDirectoryICB (lbn 404, partition 408); stream directory ICB (lbn 468, partition 472)
def le(b): return int.from_bytes(b, 'little')
def block(i, off, plus):
    f = i.get('fsd')
    return i.pblock(le(f[off+4:off+6]), le(f[off:off+4]) + plus)
HOST = 'truncate -s 8M img.img; $MKUDFFS --blocksize=2048 img.img'
CHECKS = [
    ('lvd', 212, 4, 2048),
    ('fe:/', 16, 4, 0),                           # priorRecordedNumDirectEntries
    ('fe:/', 16, 4, lambda i: le(block(i, 468, 0)[16:20])),     # stream directory too
]
