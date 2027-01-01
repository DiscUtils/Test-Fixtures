CASE = 'UDF-VAL-EA-011'; ROUTE = 0
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --media-type=hd --udfrev=0x0201 --blocksize=2048 img.img
mount -t udf -o loop img.img /mnt
mknod /mnt/node c 1 3
sync; umount /mnt
'''
CHECKS = [
    ('fe:/node', 0, 2, 266),
    ('fe:/node', 27, 1, 7),
    ('fe:/node', 56, 8, 0),
    ('fe:/node', 208, 4, 80),               # L_EA
    ('fe:/node', 212, 4, 0),                # L_AD
    ('fe:/node', 216, 2, 262),
    ('fe:/node', 232, 4, 0xFFFFFFFF), ('fe:/node', 236, 4, 0xFFFFFFFF),
    ('fe:/node', 240, 4, 12), ('fe:/node', 244, 1, 1),
    ('fe:/node', 248, 4, 56), ('fe:/node', 252, 4, 32),
    ('fe:/node', 256, 4, 1), ('fe:/node', 260, 4, 3),
    ('fe:/node', 265, 23, b'*Linux UDFFS'.ljust(23, b'\0')),
    ('fe:/node', 288, 2, b'\x04\x05'),     # OS class UNIX, OS identifier Linux
]
