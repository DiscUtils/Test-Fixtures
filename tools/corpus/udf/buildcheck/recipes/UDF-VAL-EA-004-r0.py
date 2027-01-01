CASE = 'UDF-VAL-EA-004'; ROUTE = 0
# block size left at mkudffs's default (512)
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --udfrev=0x0150 img.img
mount -t udf -o loop img.img /mnt
mknod /mnt/dev0 c 1 3
sync; umount /mnt
'''
CHECKS = [
    ('fe:/dev0', 0, 2, 261),
    ('fe:/dev0', 27, 1, 7),
    ('fe:/dev0', 168, 4, 80),               # L_EA
    ('fe:/dev0', 176, 2, 262),              # EA header descriptor
    ('fe:/dev0', 192, 4, 0xFFFFFFFF), ('fe:/dev0', 196, 4, 0xFFFFFFFF),
    ('fe:/dev0', 200, 4, 12), ('fe:/dev0', 204, 1, 1),     # deviceSpec
    ('fe:/dev0', 208, 4, 56),               # attrLength: ends at EA offset 24 + 56 = L_EA
    ('fe:/dev0', 212, 4, 32),
    ('fe:/dev0', 216, 4, 1), ('fe:/dev0', 220, 4, 3),
]
