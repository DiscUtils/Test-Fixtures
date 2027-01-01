CASE = 'UDF-VAL-NAME-013'; ROUTE = 0
GUEST = r'''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop img.img /mnt
echo lower >/mnt/abc; echo upper >/mnt/ABC
sync; umount /mnt
'''
CHECKS = [
    ('fid:/abc', 36, 2, 0),
    ('fid:/abc', 19, 1, 4),
    ('fid:/abc', 38, 4, b'\x08abc'),
    ('fid:/abc', 42, 2, bytes(2)),     # padded to 44
    ('fid:/ABC', 36, 2, 0),
    ('fid:/ABC', 19, 1, 4),
    ('fid:/ABC', 38, 4, b'\x08ABC'),
    ('fid:/ABC', 42, 2, bytes(2)),     # padded to 44
    ('data:/abc', 0, 6, b'lower\n'), ('data:/ABC', 0, 6, b'upper\n'),
]
