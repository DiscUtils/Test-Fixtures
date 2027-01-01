CASE = 'UDF-VAL-VDS-022'; ROUTE = 1
WRITER = ('udftools@1.0.0b3',)
# 4096*2048 bytes as the record says
HOST = 'truncate -s 8M img.img; $MKUDFFS --blocksize=2048 img.img'
def hexdigits(i):
    v = i.get('pvd')[73:81]
    return v if all(c in b'0123456789abcdefABCDEF' for c in v) else b'(8 hex)!'
CHECKS = [
    ('pvd', 72, 1, 8),                        # dstring compression ID
    ('pvd', 73, 8, hexdigits),
    ('pvd', 81, 8, b'LinuxUDF'),
    ('pvd', 199, 1, 17),                      # length byte
]
