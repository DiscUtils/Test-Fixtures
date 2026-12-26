CASE = 'UDF-NAME-016'; ROUTE = 1
GUEST = r'''
truncate -s 4M img.img; $MKUDFFS --udfrev=0x0102 img.img
mount -t udf -o loop img.img /mnt
echo one >/mnt/plain.txt; echo two >"/mnt/$(printf 'a\346\227\245\346\234\254')"
sync; umount /mnt
'''
CHECKS = [
    ('lvd', 240, 2, 0x0102), ('fsd', 440, 2, 0x0102),       # domain identifier revision
    ('lvidiu', 40, 2, 0x0102), ('lvidiu', 44, 2, 0x0201),   # minUDFReadRev, maxUDFWriteRev
    ('fe:/plain.txt', 0, 2, 261), ('fe:/a\u65e5\u672c', 0, 2, 261),
    ('fid:/plain.txt', 36, 2, 0),
    ('fid:/plain.txt', 19, 1, 10),
    ('fid:/plain.txt', 38, 10, b'\x08plain.txt'),
    ('fid:/a日本', 36, 2, 0),
    ('fid:/a日本', 19, 1, 7),
    ('fid:/a日本', 38, 7, b'\x10\x00ae\xe5g,'),
]
