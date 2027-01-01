CASE = 'UDF-VAL-NAME-001'; ROUTE = 0
GUEST = r'''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop img.img /mnt
echo hello >"/mnt/$(printf '\360\237\230\200a')"
sync; umount /mnt
'''
CHECKS = [
    ('fid:/😀a', 36, 2, 0),
    ('fid:/😀a', 19, 1, 7),
    ('fid:/😀a', 38, 7, b'\x10\xd8=\xde\x00\x00a'),
    ('fid:/😀a', 45, 3, bytes(3)),     # padded to 48
]
