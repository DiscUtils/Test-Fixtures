CASE = 'UDF-VAL-NAME-012'; ROUTE = 0
GUEST = r'''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop img.img /mnt
echo hello >"/mnt/$(printf 'caf\303\251')"
sync; umount /mnt
'''
CHECKS = [
    ('fid:/café', 36, 2, 0),
    ('fid:/café', 19, 1, 5),
    ('fid:/café', 38, 5, b'\x08caf\xe9'),
    ('fid:/café', 43, 1, bytes(1)),     # padded to 44
]
