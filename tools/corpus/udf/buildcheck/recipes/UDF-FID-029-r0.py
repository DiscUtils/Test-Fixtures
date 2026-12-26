CASE = 'UDF-FID-029'; ROUTE = 0
# "remount" taken as unmount and mount again, default options
GUEST = '''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop,rw img.img /mnt
touch /mnt/file1; mkdir /mnt/dir1; sync; umount /mnt
mount -t udf -o loop img.img /mnt
rm /mnt/file1; sync; umount /mnt
'''
CHECKS = [
    ('fid:/file1', 18, 1, ('mask', 4, 4)),
    ('fid:/file1', 20, 16, bytes(16)),            # whole icb long_ad zeroed
    ('fid:/file1', 38, 6, b'\x08file1'),
    ('fid:/dir1', 18, 1, ('mask', 4, 0)),
]
