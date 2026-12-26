CASE = 'UDF-BLOCK-011'; ROUTE = 0
# 3 extra zero blocks of 512 (the record's choice)
HOST = '$MKUDFFS --new-file img.img 400; truncate -s +1536 img.img'
CHECKS = [
    ('lvd', 212, 4, 512),
    ('avdp', 0, 2, lambda i: 2 if len(i.d) == 403 * 512 else 0),
    ('avdp:256', 12, 4, 256),
    ('avdp', 0, 2, lambda i: 2 if i.tag_ok(i.block(399), 2) else 0),
    ('avdp', 12, 4, lambda i: 256 if int.from_bytes(i.block(399)[12:16], 'little') == 399 else 0),
    ('avdp', 0, 2, lambda i: 2 if i.d[400 * 512:] == bytes(3 * 512) else 0),
]
