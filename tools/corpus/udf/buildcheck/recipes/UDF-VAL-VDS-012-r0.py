CASE = 'UDF-VAL-VDS-012'; ROUTE = 0
HOST = '$MKUDFFS --read-only --new-file img.img 1024'
CHECKS = [
    ('lvd', 217, 19, b'*OSTA UDF Compliant'),
    ('lvd', 242, 1, 0x02),        # soft write protect
    ('fsd', 442, 1, 0x02),        # the same in the FSD domain identifier suffix
    ('pd', 184, 4, 1),            # accessType read-only
]
