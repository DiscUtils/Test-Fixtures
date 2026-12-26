CASE = 'UDF-EFE-005'; ROUTE = 0
# 4 MiB, one file and one directory (choices)
GUEST = """
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop img.img /mnt
echo hello >/mnt/f1; mkdir /mnt/d1; sync; umount /mnt
"""
CHECKS = [
    ('lvidiu', 40, 2, 0x0201),
    ('fe:/', 0, 2, 266),
    ('fe:/f1', 0, 2, 266), ('fe:/d1', 0, 2, 266),
    ('fe:/f1', 34, 2, ('mask', 7, 3)),            # in-ICB by default
    ('data:/f1', 0, 6, b'hello\n'),
]
