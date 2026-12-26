CASE = 'UDF-LVID-018'; ROUTE = 0
def le(b): return int.from_bytes(b, 'little')
def seq(i, n):
    lvd = i.get('lvd')
    return i.block(le(lvd[436:440]) + n)
HOST = 'truncate -s 16M img.img; $MKUDFFS --media-type=cdrw img.img'
CHECKS = [
    ('lvd', 432, 4, lambda i: 32 * i.bs),
    ('lvid', 0, 2, 9),
    ('lvid', 0, 2, lambda i: 9 if i.tag_ok(seq(i, 1), 8) else 0),     # TD in the second block
    ('lvid', 0, 2, lambda i: 9 if all(seq(i, n) == bytes(i.bs) for n in range(2, 32)) else 0),   # unwritten after
]
