CASE = 'UDF-VAL-EXTENT-005'; ROUTE = 0
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --blocksize=512 --media-type=hd img.img
mount -t udf -o loop img.img /mnt
: >/mnt/empty
head -c 296 /dev/zero | tr '\\0' A >/mnt/full
sync; umount /mnt
'''
CHECKS = [
    ('fe:/empty', 0, 2, 266),
    ('fe:/empty', 34, 2, ('mask', 7, 3)),
    ('fe:/empty', 56, 8, 0), ('fe:/empty', 212, 4, 0),
    ('fe:/full', 0, 2, 266),
    ('fe:/full', 34, 2, ('mask', 7, 3)),    # still in-ICB at the limit
    ('fe:/full', 208, 4, 0),
    ('fe:/full', 56, 8, 296), ('fe:/full', 64, 8, 296), ('fe:/full', 212, 4, 296),
    ('data:/full', 0, 296, b'A' * 296),
]
