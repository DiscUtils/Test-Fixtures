CASE = 'UDF-FSD-013'; ROUTE = 0
HOST = 'truncate -s 4M img.img; $MKUDFFS img.img'
CHECKS = [('fsd', 18, 2, ('ne', 0)), ('fsd', 20, 1, ('ne', 0)), ('fsd', 21, 1, ('ne', 0))]   # year, month, day set
# NOT CHECKED that the time equals the build time
