CASE = 'UDF-VAL-ICB-011'; ROUTE = 0
# root ICB: FSD rootDirectoryICB (lbn 404, partition 408); stream directory ICB (lbn 468, partition 472)
def le(b): return int.from_bytes(b, 'little')
def block(i, off, plus):
    f = i.get('fsd')
    return i.pblock(le(f[off+4:off+6]), le(f[off:off+4]) + plus)
# 2048 blocks (choice): mkudffs 2.3 refuses worm at 3072 blocks and more ("Not enough blocks on device")
HOST = 'truncate -s 4M img.img; $MKUDFFS --media-type=worm --blocksize=2048 img.img'
CHECKS = [
    ('lvd', 212, 4, 2048),
    ('lvd', 268, 4, 1),                          # no VAT: one map
    ('pd', 184, 4, 2),                           # write once
    ('fe:/', 20, 2, 4096),
    ('fe:/', 0, 2, lambda i: 266 if block(i, 404, 1) == bytes(i.bs) else 0),   # R+1 zero, no tag
]
