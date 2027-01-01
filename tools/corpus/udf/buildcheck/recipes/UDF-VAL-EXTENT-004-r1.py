CASE = 'UDF-VAL-EXTENT-004'; ROUTE = 1
# DOUBT the route (mkudffs default) holds only the in-ICB root directory: no file data, and at the default
# revision 2.01 an extended file entry (266), not the file entry (261) the scenario also names
HOST = 'truncate -s 4M img.img; $MKUDFFS img.img'
CHECKS = [
    ('fe:/', 27, 1, 4),                    # directory
    ('fe:/', 34, 2, ('mask', 7, 3)),
    ('fe:/', 56, 8, lambda i: i.lens(i.get('fe:/'))[2]),   # informationLength = lengthAllocDescs
]
