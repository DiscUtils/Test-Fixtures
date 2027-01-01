CASE = 'UDF-VAL-ANCHOR-001'; ROUTE = 0
HOST = '$MKUDFFS --new-file --media-type=cdr img.img 1024'
def anchor(i, n):
    b = i.block(n)
    return i.tag_ok(b, 2)
# the AVDP tag identifier (2) is expected only if the condition holds, else 0
def holds(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0)
CHECKS = [
    ('avdp', 12, 4, 256),
    holds(lambda i: not anchor(i, i.nblocks - 257)),
    holds(lambda i: not anchor(i, i.nblocks - 1)),
    # the image ends at the VAT file entry
    holds(lambda i: i.block(i.nblocks - 1) == i.vatfe()),
    ('pd', 184, 4, 2),             # write once
    ('pmap:1', 5, 23, b'*UDF Virtual Partition\0'),
    ('lvd', 212, 4, 2048),
]
