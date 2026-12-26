CASE = 'UDF-VAT-032'; ROUTE = 0
# img.img is the unclosed variant, closed.img the closed one
HOST = """
$MKUDFFS --media-type=cdr --vat img.img 1024
$MKUDFFS --media-type=cdr --vat --closed closed.img 1024
"""
def anchor(i, n):
    return i.tag_ok(i.block(n), 2)
CHECKS = []
for p in ('', 'closed!'):
    CHECKS += [
        (p + 'pd', 184, 4, 2),                            # write once
        (p + 'pd', 56, 4, 0), (p + 'pd', 64, 4, 0),       # no allocation info
        (p + 'pmap:0', 0, 1, 1), (p + 'pmap:1', 5, 22, b'*UDF Virtual Partition'),
        (p + 'vatfe', 0, 16, lambda i: i.block(i.nblocks - 1)[:16]),   # VAT ICB in the last block
        (p + 'lvid', 28, 4, 0),                           # integrity open
    ]
CHECKS += [
    ('avdp', 0, 2, lambda i: 2 if not anchor(i, i.nblocks - 257) and not anchor(i, i.nblocks - 1) else 0),
    ('closed!avdp:N-256', 12, 4, 257),                    # second anchor at N-257 = 257
    ('closed!avdp', 0, 2, lambda i: 2 if i.nblocks == 514 and not anchor(i, i.nblocks - 1) else 0),
]
