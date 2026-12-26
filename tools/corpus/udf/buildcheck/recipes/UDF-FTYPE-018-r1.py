CASE = 'UDF-FTYPE-018'; ROUTE = 1
GUEST = '''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop,rw,adinicb img.img /mnt
mkdir /mnt/d; sync; umount /mnt
'''
CHECKS = [
    ('fe:/d', 27, 1, 4), ('fe:/d', 34, 2, ('mask', 7, 3)),
    ('fe:/d', 56, 8, 40),                                                    # the parent FID only
    ('fe:/d', 212, 4, lambda i: int.from_bytes(i.get('fe:/d')[56:64], 'little')),
]
