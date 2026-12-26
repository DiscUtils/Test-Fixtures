CASE = 'UDF-VDS-016'; ROUTE = 0
HOST = '$MKUDFFS --new-file img.img 4096'
CHECKS = [('pvd', 60, 2, 2), ('pvd', 62, 2, 3), ('pvd', 64, 4, 1), ('pvd', 68, 4, 1)]
# NOT CHECKED the other-level and other-list variants (field-edit route)
