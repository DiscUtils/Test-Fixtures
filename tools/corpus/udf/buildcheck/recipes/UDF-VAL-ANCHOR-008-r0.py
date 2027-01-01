CASE = 'UDF-VAL-ANCHOR-008'; ROUTE = 0
WRITER = ('udftools@1.3',)
HOST = r'''
truncate -s 8M img.img; $MKUDFFS --blocksize=2048 img.img 4096
'''
CHECKS = [
    ('avdp', 20, 4, 257),                     # main VDS location
    ('avdp', 16, 4, 16 * 2048),
    ('lvd', 436, 4, 273),                     # LVID
    ('pd', 188, 4, ('ne', 0)),
    ('pd', 188, 4, lambda i: max(int.from_bytes(i.get('pd')[188:192], 'little'), 274)),   # partition after the LVID
    ('avdp', 0, 2, lambda i: 2 if not any(i.d[24 * 2048:256 * 2048]) else 0xDEAD),        # unused up to the anchor
    ('avdp', 0, 2, lambda i: 2 if [n for _, n, _ in i.fids(*i.lookup('')) if n] == [] else 0xDEAD),
]
