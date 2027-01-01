CASE = 'UDF-VAL-VDS-022'; ROUTE = 0
HOST = '$MKUDFFS --new-file --blocksize=2048 --fullvsid=0123abcdLinuxUDF img.img 4096'
CHECKS = [
    ('pvd', 72, 128, b'\x080123abcdLinuxUDF' + bytes(110) + b'\x11'),
    ('lvd', 212, 4, 2048),
]
