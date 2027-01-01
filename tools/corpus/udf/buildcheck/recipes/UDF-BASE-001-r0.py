CASE = 'UDF-BASE-001'; ROUTE = 0
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --blocksize=512 --media-type=hd img.img
mount -t udf -o loop,noadinicb,shortad img.img /mnt
head -c 512 /dev/zero | tr '\\0' A >/mnt/f; sync; umount /mnt
'''
CHECKS = [
    ('fe:/f', 34, 2, ('mask', 7, 0)), ('nads:/f', 0, 4, 1),
    ('ad:/f:0', 0, 4, 512),                # type 0, length one block
    ('data:/f', 0, 512, b'A' * 512),
]
