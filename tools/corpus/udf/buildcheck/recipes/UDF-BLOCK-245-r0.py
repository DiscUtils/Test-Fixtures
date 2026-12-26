CASE = 'UDF-BLOCK-245'; ROUTE = 0
WRITER = ('udftools@1.3',)
HOST = r'''
truncate -s 819200 img.img; $MKUDFFS img.img 400
'''
CHECKS = [
    ('avdp', 0, 2, 2),
    ('avdp', 0, 2, lambda i: 2 if i.nblocks == 400 and i.bs == 2048 else 0xDEAD),
    ('avdp', 0, 2, lambda i: 2 if i.tag_ok(i.block(143), 2) else 0xDEAD),     # N-257, before the anchor at 256
    ('avdp', 0, 2, lambda i: 2 if i.tag_ok(i.block(399), 2) else 0xDEAD),
    ('avdp', 0, 2, lambda i: 2 if [n for _, n, _ in i.fids(*i.lookup('')) if n] == [] else 0xDEAD),
]
