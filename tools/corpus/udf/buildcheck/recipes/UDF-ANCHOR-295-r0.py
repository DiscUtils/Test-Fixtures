# one anchor, at block 199 (N)
CASE = 'UDF-ANCHOR-295'; ROUTE = 0
WRITER = ('udftools@2.0',)
HOST = r'''
truncate -s 102400 img.img; $MKUDFFS --blocksize=512 img.img
test "$(stat -c %s img.img)" = 102400
'''
CHECKS = [
    ('avdp:N', 0, 2, 2),
    ('avdp:N', 16, 4, 8192),
    ('avdp:N', 24, 4, 8192),
    ('avdp:N', 28, 4, ('ne', 0)),
    ('avdp:N', 28, 4, lambda i: int.from_bytes(i.avdp('N')[28:32], 'little') if i.avdp('N')[28:32] != i.avdp('N')[20:24] else 0xDEADBEEF),
    ('rvds:1', 0, 2, 1),                # a reserve sequence with its own PVD
    ('lvd', 432, 4, 8192),              # LVID extent
]
