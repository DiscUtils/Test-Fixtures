CASE = 'UDF-VAL-DIR-002'; ROUTE = 0
GUEST = '''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop,rw img.img /mnt
touch /mnt/file1; mkdir /mnt/dir1; sync; umount /mnt
'''
CHECKS = [
    ('fid:/dir1', 18, 1, ('mask', 2, 2)), ('fid:/file1', 18, 1, 0),
    ('fe:/dir1', 27, 1, 4), ('fe:/file1', 27, 1, 5),
]
