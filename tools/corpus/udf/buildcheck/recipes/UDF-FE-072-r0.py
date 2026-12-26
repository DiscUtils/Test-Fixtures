CASE = 'UDF-FE-072'; ROUTE = 0
WRITER = ('linux@2.6.12',)
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --blocksize=2048 --udfrev=0x0150 img.img
'''
JOB = '''
mount @D1 /mnt udf -
write /mnt/f1 0 2 x
sync
umount /mnt
'''
CHECKS = [
    ('fe:/f1', 0, 2, 261),
    ('fe:/f1', 108, 4, 0),                    # checkpoint
]
