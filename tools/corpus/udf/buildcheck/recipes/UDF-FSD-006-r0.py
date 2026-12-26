CASE = 'UDF-FSD-006'; ROUTE = 0
HOST = 'truncate -s 4M img.img; $MKUDFFS img.img'
CHECKS = [('fsd', 28, 2, 3), ('fsd', 30, 2, 3)]
# NOT CHECKED NetBSD newfs_udf writes 3/3
