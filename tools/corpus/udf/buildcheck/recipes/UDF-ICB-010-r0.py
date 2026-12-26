CASE = 'UDF-ICB-010'; ROUTE = 0
# root ICB: FSD rootDirectoryICB (lbn 404, partition 408); stream directory ICB (lbn 468, partition 472)
def le(b): return int.from_bytes(b, 'little')
def block(i, off, plus):
    f = i.get('fsd')
    return i.pblock(le(f[off+4:off+6]), le(f[off:off+4]) + plus)
HOST = 'truncate -s 8M img.img; $MKUDFFS --strategy=4096 img.img'
CHECKS = [
    ('fe:/', 20, 2, 4096),
    ('fe:/', 22, 2, 1),
    ('fe:/', 24, 2, 2),
    ('fe:/', 20, 2, lambda i: le(block(i, 468, 0)[20:22])),     # every file entry
    ('fe:/', 22, 2, lambda i: le(block(i, 468, 0)[22:24])),
]
