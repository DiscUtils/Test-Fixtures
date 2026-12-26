CASE = 'UDF-FE-120'; ROUTE = 0
WRITER = ('linux@2.6.20',)
# era: the regression is in v2.6.19..v2.6.21; 2.6.20 as written
HOST = r'''
truncate -s 8M img.img; $MKUDFFS --blocksize=2048 --media-type=hd --udfrev=0x0150 img.img
'''
JOB = '''
mount @D1 /mnt udf -
mkdir /mnt/d
mkdir /mnt/d/s1
mkdir /mnt/d/s2
rmdir /mnt/d/s1
rmdir /mnt/d/s2
sync
umount /mnt
'''
CHECKS = [
    ('fe:/d', 0, 2, 261),                          # File Entry at revision 1.50
    ('fe:/d', 48, 2, 3),                           # itself plus the two removed subdirectories
    ('fid:/d/s1', 18, 1, ('mask', 4, 4)),
    ('fid:/d/s2', 18, 1, ('mask', 4, 4)),
]
