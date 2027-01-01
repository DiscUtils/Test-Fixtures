CASE = 'UDF-BASE-013'; ROUTE = 0
GUEST = '''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop,rw img.img /mnt
: >/mnt/a; sync; umount /mnt
'''
CHECKS = [
    ('fid:/a', 19, 1, 2), ('fid:/a', 36, 2, 0), ('fid:/a', 38, 2, b'\x08a'),
    ('fid:/a', 10, 2, 24),                   # 40 bytes, no padding
]
