CASE = 'UDF-LVID-006'; ROUTE = 0
# root ICB: FSD rootDirectoryICB (lbn 404, partition 408); stream directory ICB (lbn 468, partition 472)
def le(b): return int.from_bytes(b, 'little')
def block(i, off, plus):
    f = i.get('fsd')
    return i.pblock(le(f[off+4:off+6]), le(f[off:off+4]) + plus)
HOST = 'truncate -s 8M img.img; $MKUDFFS img.img'
CHECKS = [
    ('lvid', 40, 8, 16),
    ('fe:/', 200, 8, 0),                           # root uniqueID
    ('fe:/', 200, 8, lambda i: le(block(i, 468, 0)[200:208])),   # stream directory also 0
]
