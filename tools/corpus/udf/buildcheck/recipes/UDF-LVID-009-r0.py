CASE = 'UDF-LVID-009'; ROUTE = 0
# the two function checks fail when month or day is out of range
HOST = 'truncate -s 8M img.img; $MKUDFFS img.img'
CHECKS = [
    ('lvid', 18, 2, ('ne', 0)),                    # year
    ('lvid', 20, 1, lambda i: i.get('lvid')[20] if 1 <= i.get('lvid')[20] <= 12 else 1 + (i.get('lvid')[20] == 1)),
    ('lvid', 21, 1, lambda i: i.get('lvid')[21] if 1 <= i.get('lvid')[21] <= 31 else 1 + (i.get('lvid')[21] == 1)),
]
