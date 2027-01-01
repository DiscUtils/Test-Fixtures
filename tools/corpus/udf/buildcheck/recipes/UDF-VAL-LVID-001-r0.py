CASE = 'UDF-VAL-LVID-001'; ROUTE = 0
def le(b): return int.from_bytes(b, 'little')
def seq(i, n):
    lvd = i.get('lvd')
    return i.block(le(lvd[436:440]) + n)
# DOUBT the record says the sequence ends in a terminating descriptor, but the driver source says the hd LVID extent is 1 block, so mkudffs writes none
HOST = 'truncate -s 8M img.img; $MKUDFFS img.img'
CHECKS = [
    ('lvid', 28, 4, 1),                           # close
    ('lvid', 32, 4, 0),                           # nextIntegrityExt length
    ('lvid', 72, 4, 1),
    ('lvid', 120, 4, 0),
    ('lvid', 124, 4, 1),
    ('lvd', 268, 4, 1),
    ('pmap:0', 0, 1, 1),
    ('lvd', 212, 4, 512),
    ('lvd', 240, 2, 0x0201),
    ('lvid', 0, 2, lambda i: 9 if le(i.get('lvd')[432:436]) >= 2 * i.bs and i.tag_ok(seq(i, 1), 8) else 0),   # sequence ends in a TD
]
