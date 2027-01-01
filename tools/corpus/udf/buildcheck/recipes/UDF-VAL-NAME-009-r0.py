CASE = 'UDF-VAL-NAME-009'; ROUTE = 0
GUEST = r'''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop img.img /mnt
echo one >/mnt/plain.txt
echo two >"/mnt/$(printf 'caf\303\251')"
echo three >"/mnt/$(printf 'a\346\227\245\346\234\254')"
sync; umount /mnt
'''
CHECKS = [
    ('fid:/plain.txt', 36, 2, 0),
    ('fid:/plain.txt', 19, 1, 10),
    ('fid:/plain.txt', 38, 10, b'\x08plain.txt'),
    ('fid:/café', 36, 2, 0),
    ('fid:/café', 19, 1, 5),
    ('fid:/café', 38, 5, b'\x08caf\xe9'),
    ('fid:/a日本', 36, 2, 0),
    ('fid:/a日本', 19, 1, 7),
    ('fid:/a日本', 38, 7, b'\x10\x00ae\xe5g,'),
]
