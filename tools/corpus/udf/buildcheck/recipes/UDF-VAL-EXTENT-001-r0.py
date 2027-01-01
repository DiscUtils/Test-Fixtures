CASE = 'UDF-VAL-EXTENT-001'; ROUTE = 0
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --blocksize=512 --media-type=hd img.img
mount -t udf -o loop,noadinicb,shortad img.img /mnt
head -c 512 /dev/zero | tr '\\0' A >/mnt/f
sync; umount /mnt
'''
CHECKS = [
    ('fe:/f', 0, 2, 266),
    ('fe:/f', 34, 2, ('mask', 7, 0)),       # short_ad
    ('fe:/f', 56, 8, 512),
    ('fe:/f', 212, 4, 8),                   # one 8-byte AD
    ('nads:/f', 0, 4, 1),
    ('ad:/f:0', 0, 4, 512),                 # type 0, 1 block
    ('fe:/f', 216, 8, lambda i: i.get('ad:/f:0')),   # after L_EA bytes (L_EA 0)
    ('fe:/f', 208, 4, 0),
    ('data:/f', 0, 512, b'A' * 512),
]
