CASE = 'UDF-FTYPE-006'; ROUTE = 0
GUEST = '''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop,rw img.img /mnt
echo data >/mnt/subject; sync; umount /mnt
'''
CHECKS = [('fe:/subject', 0, 2, 266), ('fe:/subject', 27, 1, 5), ('fe:/subject', 56, 8, 5), ('data:/subject', 0, 5, b'data\n')]
