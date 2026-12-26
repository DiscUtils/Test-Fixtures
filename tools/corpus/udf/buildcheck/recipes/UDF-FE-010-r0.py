CASE = 'UDF-FE-010'; ROUTE = 0
# 4 MiB (choice)
HOST = 'truncate -s 4M img.img; $MKUDFFS --space=unalloctable img.img'
def use_ident(i):
    p = i.get('pd')
    b = i.block(int.from_bytes(p[188:192], 'little') + int.from_bytes(p[60:64], 'little'))
    return int.from_bytes(b[:2], 'little') if i.tag_ok(b) else 0
CHECKS = [
    ('pd', 56, 4, ('ne', 0)),                                     # unallocSpaceTable named
    ('pd', 0, 2, lambda i: 5 if use_ident(i) == 263 else 0),      # it is an unallocated space entry (tag 263)
]
