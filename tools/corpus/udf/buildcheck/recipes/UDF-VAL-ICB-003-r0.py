CASE = 'UDF-VAL-ICB-003'; ROUTE = 0
# major 7, minor 3 (the record only asks for both below 256)
GUEST = '''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop,rw img.img /mnt
mknod /mnt/subject b 7 3; sync; umount /mnt
'''
F = 'fe:/subject'
CHECKS = [
    (F, 27, 1, 6), (F, 208, 4, 80), (F, 216, 2, 262),
    (F, 240, 4, 12), (F, 244, 1, 1), (F, 256, 4, 7), (F, 260, 4, 3),
]
