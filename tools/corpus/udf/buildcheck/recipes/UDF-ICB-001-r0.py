CASE = 'UDF-ICB-001'; ROUTE = 0
# root ICB: FSD rootDirectoryICB (lbn 404, partition 408); stream directory ICB (lbn 468, partition 472)
def le(b): return int.from_bytes(b, 'little')
def block(i, off, plus):
    f = i.get('fsd')
    return i.pblock(le(f[off+4:off+6]), le(f[off:off+4]) + plus)
HOST = 'truncate -s 8M img.img; $MKUDFFS --blocksize=2048 img.img'
CHECKS = [
    ('lvd', 212, 4, 2048),
    ('fe:/', 20, 2, 4),
    ('fe:/', 22, 2, 0),
    ('fe:/', 24, 2, 1),
    ('fsd', 400, 4, 2048),                      # one block for the root ICB
    ('fe:/', 0, 2, 266),
    ('fe:/', 20, 2, lambda i: le(block(i, 468, 0)[20:22])),     # stream directory: strategy 4
    ('fe:/', 24, 2, lambda i: le(block(i, 468, 0)[24:26])),     # stream directory: numEntries 1
]
# NOT CHECKED the block after the file entry is not read (reader behaviour)
