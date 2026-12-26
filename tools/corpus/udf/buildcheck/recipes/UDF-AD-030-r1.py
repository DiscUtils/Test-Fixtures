CASE = 'UDF-AD-030'; ROUTE = 1
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --udfrev=0x0150 --blocksize=2048 img.img
mount -t udf -o loop,longad img.img /mnt
head -c 4096 /dev/zero | tr '\\0' A >/mnt/f
truncate -s 10240 /mnt/f
sync; umount /mnt
'''
CHECKS = [
    ('fe:/f', 0, 2, 261),
    ('fe:/f', 34, 2, ('mask', 7, 1)),
    ('fe:/f', 56, 8, 10240),
    ('fe:/f', 172, 4, 32),
    ('nads:/f', 0, 4, 2),
    ('ad:/f:0', 0, 4, 4096),
    ('ad:/f:1', 0, 4, 0x80000000 | 6144), ('ad:/f:1', 4, 6, bytes(6)),
]
