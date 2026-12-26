CASE = 'UDF-EA-001'; ROUTE = 0
# block size left at mkudffs's default (512); 3 blocks = 1536 bytes
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --udfrev=0x0150 img.img
mount -t udf -o loop,rw,shortad img.img /mnt
head -c 1536 /dev/zero | tr '\\0' A >/mnt/f
sync; umount /mnt
'''
CHECKS = [
    ('fe:/f', 0, 2, 261),
    ('fe:/f', 168, 4, 0),                   # L_EA
    ('fe:/f', 34, 2, ('mask', 7, 0)),
    ('fe:/f', 172, 4, 8),
    ('nads:/f', 0, 4, 1),
    ('fe:/f', 176, 4, 1536),                # the short_ad sits at byte 176
    ('data:/f', 0, 1536, b'A' * 1536),
    ('fe:/', 168, 4, 0),                    # mkudffs's directory has L_EA 0 too
]
