CASE = 'UDF-FSD-003'; ROUTE = 0
HOST = '$MKUDFFS --media-type=cdr --closed --new-file img.img 4096'
CHECKS = [
    ('lvd', 268, 4, 2),
    ('pmap:0', 0, 1, 1), ('pmap:1', 0, 1, 2), ('pmap:1', 5, 22, b'*UDF Virtual Partition'),
    ('lvd', 256, 2, 1),                        # FSD in reference 1
    ('fsd', 0, 2, 256),
    ('fsd', 408, 2, 1),                        # root ICB in reference 1
]
