# no anchor at 256: the reader takes the one at 512
CASE = 'UDF-ANCHOR-245'; ROUTE = 0
WRITER = ('udftools@1.3',)
HOST = 'truncate -s 8M img.img; $MKUDFFS --bridge img.img 4096'
CHECKS = [
    ('avdp:512', 0, 2, lambda i: 2 if all(i.tag_ok(i.block(n), 2) for n in (512, 3839, 4095)) else 0xDEAD),
    ('avdp:512', 0, 2, lambda i: 2 if not i.tag_ok(i.block(256), 2) else 0xDEAD),
    ('avdp:512', 0, 2, lambda i: 2 if not any(s in i.d[:1 << 20] for s in (b'BEA01', b'NSR02', b'NSR03', b'TEA01')) else 0xDEAD),
    ('avdp:512', 0, 2, lambda i: 2 if [n for _, n, _ in i.fids(*i.lookup('')) if n] == [] else 0xDEAD),
]
