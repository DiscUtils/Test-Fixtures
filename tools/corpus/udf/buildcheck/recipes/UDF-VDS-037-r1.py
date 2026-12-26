CASE = 'UDF-VDS-037'; ROUTE = 1
# <blocks> chosen as 2048
HOST = '$MKUDFFS --media-type=dvd --new-file img.img 2048'
CHECKS = [
    ('pd', 184, 4, 1),                       # access type read-only
    ('lvd', 432, 4, lambda i: i.bs),         # one-block LVID extent
    ('lvid', 0, 2, 9),
]
