CASE = 'UDF-VAL-ICB-006'; ROUTE = 1
# short target: 'target'
GUEST = '''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop,rw,noadinicb img.img /mnt
ln -s target /mnt/subject; sync; umount /mnt
'''
PC = b'\x05\x07\x00\x00\x08target'
CHECKS = [
    ('fe:/subject', 27, 1, 12), ('fe:/subject', 34, 2, ('mask', 7, 1)), ('fe:/subject', 56, 8, 11),
    ('nads:/subject', 0, 4, 1), ('ad:/subject:0', 0, 4, 11),       # one extent trimmed to informationLength
    ('data:/subject', 0, 11, PC),
]
