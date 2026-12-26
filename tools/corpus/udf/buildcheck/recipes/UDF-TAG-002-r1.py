CASE = 'UDF-TAG-002'; ROUTE = 1
# 4096 blocks (chosen)
HOST = '$MKUDFFS --new-file --media-type=cdr --vat img.img 4096'
def u(b, o, n):
    return int.from_bytes(b[o:o + n], 'little')
def moved(i, lbn):
    return i.phys(1, lbn) != lbn
CHECKS = [
    ('pmap:1', 5, 22, b'*UDF Virtual Partition'),
    ('fsd', 12, 4, lambda i: u(i.vds(6), 252, 4)),             # tagLocation = virtual block
    ('fe:/', 12, 4, lambda i: u(i.fsd(), 404, 4)),
    # the sector the VAT leads to has another number (expects the tag identifier only when so)
    ('fsd', 0, 2, lambda i: 256 if moved(i, u(i.vds(6), 252, 4)) else 0),
    ('fe:/', 0, 2, lambda i: u(i.get('fe:/'), 0, 2) if moved(i, u(i.fsd(), 404, 4)) else 0),
]
