CASE = 'UDF-VAL-EA-001'; ROUTE = 0
# block size left at mkudffs's default (512)
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --udfrev=0x0201 img.img
mount -t udf -o loop,noadinicb,shortad img.img /mnt
head -c 512 /dev/zero | tr '\\0' A >/mnt/f
sync; umount /mnt
'''
CHECKS = [
    ('fe:/f', 0, 2, 266),
    ('fe:/f', 208, 4, 0),                   # L_EA
    ('fe:/f', 34, 2, ('mask', 7, 0)),
    ('fe:/f', 212, 4, 8),
    ('fe:/f', 216, 4, 512),                 # the short_ad sits at byte 216
    ('data:/f', 0, 512, b'A' * 512),
]
