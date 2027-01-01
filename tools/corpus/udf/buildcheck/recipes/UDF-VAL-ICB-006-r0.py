CASE = 'UDF-VAL-ICB-006'; ROUTE = 0
# short target: 'target'
GUEST = '''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop,rw img.img /mnt
ln -s target /mnt/subject; sync; umount /mnt
'''
PC = b'\x05\x07\x00\x00\x08target'
CHECKS = [
    ('fe:/subject', 27, 1, 12), ('fe:/subject', 34, 2, ('mask', 7, 3)), ('fe:/subject', 56, 8, 11),
    ('data:/subject', 0, 11, PC),
]
# NOT CHECKED mode S_IFLNK|0777 (forced by the reader, not a byte claim)
