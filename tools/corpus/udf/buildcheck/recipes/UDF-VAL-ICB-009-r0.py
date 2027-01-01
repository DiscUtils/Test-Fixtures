CASE = 'UDF-VAL-ICB-009'; ROUTE = 0
# root ICB: FSD rootDirectoryICB (lbn 404, partition 408); stream directory ICB (lbn 468, partition 472)
def le(b): return int.from_bytes(b, 'little')
def block(i, off, plus):
    f = i.get('fsd')
    return i.pblock(le(f[off+4:off+6]), le(f[off:off+4]) + plus)
# the block after the root file entry is a terminal entry (tag 260, file type 11); got is the root's EFE tag ident (266)
def te(i):
    b = block(i, 404, 1)
    return 266 if i.tag_ok(b, 260) and b[27] == 11 else 0
HOST = 'truncate -s 8M img.img; $MKUDFFS --strategy=4096 --blocksize=2048 img.img'
CHECKS = [
    ('lvd', 212, 4, 2048),
    ('fe:/', 20, 2, 4096),
    ('fe:/', 22, 2, 1),
    ('fe:/', 24, 2, 2),
    ('fe:/', 0, 2, te),                          # terminal entry at R+1
    ('fe:/', 20, 2, lambda i: le(block(i, 468, 0)[20:22])),   # stream directory has the same strategy
    ('fe:/', 24, 2, lambda i: le(block(i, 468, 0)[24:26])),
    ('fe:/', 0, 2, lambda i: 266 if not i.tag_ok(block(i, 468, 1), 260) else 0),   # no terminal entry after the stream directory
]
