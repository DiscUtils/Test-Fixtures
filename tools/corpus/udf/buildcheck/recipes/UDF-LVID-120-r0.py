CASE = 'UDF-LVID-120'; ROUTE = 0
WRITER = ('linux@5.17',)
GUEST = '''
truncate -s 8M img.img; $MKUDFFS img.img
mount -t udf -o loop img.img /mnt
: >/mnt/a; ln /mnt/a /mnt/b; sync; umount /mnt
'''
CHECKS = [
    ('lvidiu', 32, 4, 1),                          # numFiles counts the inode once
    ('fe:/a', 48, 2, 2),
    ('fid:/a', 24, 6, lambda i: i.get('fid:/b')[24:30]),
]
