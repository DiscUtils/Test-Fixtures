CASE = 'UDF-DMG-ANCHOR-009'; ROUTE = 0
WRITER = ('udftools@2.2',)
HOST = r'''
$MKUDFFS --new-file --media-type=cdr --blocksize=2048 img.img 4096
'''
CHECKS = [
    ('pmap:1', 5, 22, b'*UDF Virtual Partition'),
    ('avdp', 0, 2, 2),
    ('avdp', 0, 2, lambda i: 2 if i.tag_ok(i.block(3839), 2) else 0xDEAD),     # second anchor at N-257
    ('avdp', 0, 2, lambda i: 2 if i.nblocks == 3840 else 0xDEAD),              # image ends at it (none at N-1)
    ('vatfe', 12, 4, lambda i: int.from_bytes(i.vatfe()[12:16], 'little') if i.nblocks > 0 else 0),
    ('avdp', 0, 2, lambda i: 2 if max(n for n in range(257, 3836) if i.block(n)[:2] in (b'\x05\x01', b'\x0a\x01')) < 400 else 0xDEAD),
]
