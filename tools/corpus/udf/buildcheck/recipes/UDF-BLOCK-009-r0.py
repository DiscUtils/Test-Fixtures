CASE = 'UDF-BLOCK-009'; ROUTE = 0
HOST = '$MKUDFFS --new-file img.img 400'
CHECKS = [
    ('lvd', 212, 4, 512),
    ('avdp', 0, 2, lambda i: 2 if len(i.d) == 400 * 512 else 0),
    ('avdp:256', 12, 4, 256), ('avdp:N', 0, 2, 2), ('avdp:N', 12, 4, 399),
    ('avdp', 0, 2, lambda i: 2 if not i.tag_ok(i.block(400 - 257), 2) else 0),   # no anchor at N-257
    ('avdp', 20, 4, ('ne', 96)),                                                  # MVDS not at block 96
]
