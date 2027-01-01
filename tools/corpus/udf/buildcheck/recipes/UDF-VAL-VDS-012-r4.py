CASE = 'UDF-VAL-VDS-012'; ROUTE = 4
HOST = '$MKUDFFS --new-file img.img 1024'
CHECKS = [('lvd', 217, 19, b'*OSTA UDF Compliant'), ('lvd', 242, 1, 0)]
