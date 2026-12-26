CASE = 'UDF-ICB-011'; ROUTE = 0
# root ICB: FSD rootDirectoryICB (lbn 404, partition 408); stream directory ICB (lbn 468, partition 472)
def le(b): return int.from_bytes(b, 'little')
def block(i, off, plus):
    f = i.get('fsd')
    return i.pblock(le(f[off+4:off+6]), le(f[off:off+4]) + plus)
# the block after the root file entry is a terminal entry (tag 260, file type 11); got is the root's EFE tag ident (266)
def te(i):
    b = block(i, 404, 1)
    return 266 if i.tag_ok(b, 260) and b[27] == 11 else 0
HOST = 'truncate -s 8M img.img; $MKUDFFS --strategy=4096 img.img'
CHECKS = [
    ('fe:/', 20, 2, 4096),
    ('fe:/', 0, 2, te),
]
