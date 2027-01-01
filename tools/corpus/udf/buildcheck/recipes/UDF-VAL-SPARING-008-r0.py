CASE = 'UDF-VAL-SPARING-008'; ROUTE = 0
# 8192 blocks (the record's choice)
HOST = '$MKUDFFS --new-file --spartable=2 --udfrev=0x0201 img.img 8192'
def bad_entries(t):
    def f(i):
        b = i.sparing_table(t)
        first = int.from_bytes(b[60:64], 'little')
        ok = all(b[56 + 8 * k:60 + 8 * k] == b'\xff' * 4 and
                 int.from_bytes(b[60 + 8 * k:64 + 8 * k], 'little') == first + k for k in range(1024))
        return 0 if ok else 1
    return f
CHECKS = [
    ('lvd', 212, 4, 512),
    ('pmap:0', 40, 2, 1), ('pmap:0', 42, 1, 2), ('pmap:0', 44, 4, 8248),
    ('st:0', 48, 2, 1024), ('st:1', 48, 2, 1024),
    # every entry unused, mapped consecutive (expects tag identifier 0 when so)
    ('st:0', 0, 2, bad_entries(0)), ('st:1', 0, 2, bad_entries(1)),
]
# NOT CHECKED the mount failure (reader behaviour, no bytes)
