CASE = 'UDF-FTYPE-012'; ROUTE = 0
def le(b, o, n):
    return int.from_bytes(b[o:o + n], 'little')

HOST = 'truncate -s 4M img.img; $MKUDFFS --media-type=hd --strategy=4096 img.img'
def te(i, o, n):
    return le(i.pblock(0, le(i.fsd(), 404, 4) + 1), o, n)     # the block after the root ICB
def terminal(i):
    for o, n, want in ((0, 2, 260), (20, 2, 4096), (24, 2, 2), (27, 1, 11)):
        if te(i, o, n) != want:
            return te(i, o, n)
    return 256
CHECKS = [
    ('fe:/', 20, 2, 4096),
    ('fsd', 0, 2, terminal),                   # tag 260, strategy 4096, 2 entries, fileType 11
]
