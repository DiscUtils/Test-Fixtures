CASE = 'UDF-VAL-ICB-005'; ROUTE = 0
GUEST = '''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop,rw img.img /mnt
mkfifo /mnt/subject; sync; umount /mnt
'''
CHECKS = [('fe:/subject', 27, 1, 9), ('fe:/subject', 208, 4, 0), ('fe:/subject', 56, 8, 0), ('fe:/subject', 212, 4, 0)]
