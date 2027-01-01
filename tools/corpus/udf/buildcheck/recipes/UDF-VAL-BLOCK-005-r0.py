CASE = 'UDF-VAL-BLOCK-005'; ROUTE = 0
# 1000 extra zero bytes (the record's choice)
HOST = '$MKUDFFS --new-file --blocksize=2048 img.img 4096; truncate -s +1000 img.img'
CHECKS = [
    ('lvd', 212, 4, 2048),
    ('avdp', 0, 2, lambda i: 2 if len(i.d) == 4096 * 2048 + 1000 else 0),
    ('avdp', 0, 2, lambda i: 2 if i.d[-1000:] == bytes(1000) else 0),
    ('avdp:256', 12, 4, 256), ('avdp:N-256', 12, 4, 3839), ('avdp:N', 12, 4, 4095),
]
