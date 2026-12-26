CASE = 'UDF-ANCHOR-003'; ROUTE = 0
# the route's cdr is built; the dvdr and bdr variants are not
HOST = '$MKUDFFS --new-file --media-type=cdr --closed img.img 1024'
def anchor(i, n):
    b = i.block(n)
    return i.tag_ok(b, 2)
# the AVDP tag identifier (2) is expected only if the condition holds, else 0
def holds(cond):
    return ('avdp', 0, 2, lambda i: 2 if cond(i) else 0)
CHECKS = [
    ('avdp', 12, 4, 256),
    ('avdp:N-256', 12, 4, 257),
    holds(lambda i: i.nblocks == 514),             # VAT block 513 is the last
    holds(lambda i: i.block(513) == i.vatfe()),
    holds(lambda i: not anchor(i, 513)),
    ('lvid', 28, 4, 0),            # integrity stays open
]
