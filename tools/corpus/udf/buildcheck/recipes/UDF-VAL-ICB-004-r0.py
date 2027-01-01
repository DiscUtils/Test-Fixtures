CASE = 'UDF-VAL-ICB-004'; ROUTE = 0
GUEST = '''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop,rw img.img /mnt
mknod /mnt/subject c 1 3; sync; umount /mnt
'''
F = 'fe:/subject'
CHECKS = [
    (F, 27, 1, 7), (F, 56, 8, 0), (F, 212, 4, 0), (F, 208, 4, 80), (F, 216, 2, 262),
    (F, 240, 4, 12), (F, 244, 1, 1), (F, 248, 4, 56), (F, 256, 4, 1), (F, 260, 4, 3),
]
