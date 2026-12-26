CASE = 'UDF-VDS-019'; ROUTE = 0
HOST = '$MKUDFFS --new-file img.img 4096'
CHECKS = [
    ('pvd', 345, 18, b'*Linux mkudffs 2.3'),              # appIdent
    ('pvd', 389, 12, b'*Linux UDFFS'),                    # impIdent
    ('pvd', 412, 2, b'\x04\x05'),                         # OS class UNIX, OS id Linux
]
