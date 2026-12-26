CASE = 'UDF-VDS-036'; ROUTE = 0
HOST = '$MKUDFFS --new-file img.img 1024'
CHECKS = [('lvd', 264, 4, 6), ('lvd', 268, 4, 1), ('pmap:0', 0, 1, 1), ('pmap:0', 1, 1, 6)]
