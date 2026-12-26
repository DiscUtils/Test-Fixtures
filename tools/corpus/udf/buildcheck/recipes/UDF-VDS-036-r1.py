CASE = 'UDF-VDS-036'; ROUTE = 1
# <blocks> chosen as 2048
HOST = '$MKUDFFS --media-type=dvdr --new-file img.img 2048'
CHECKS = [
    ('lvd', 264, 4, 70), ('lvd', 268, 4, 2),
    ('pmap:0', 0, 1, 1), ('pmap:0', 1, 1, 6),
    ('pmap:1', 0, 1, 2), ('pmap:1', 1, 1, 64), ('pmap:1', 5, 22, b'*UDF Virtual Partition'),
    ('pd', 184, 4, 2),            # access type 2
    ('fid:/', 28, 2, 1),          # FID partition reference 1 (the root's parent FID)
]
