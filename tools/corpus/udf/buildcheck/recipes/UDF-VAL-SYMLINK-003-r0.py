CASE = 'UDF-VAL-SYMLINK-003'; ROUTE = 0
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --blocksize=512 --media-type=hd img.img
mount -t udf -o loop img.img /mnt
ln -s ../a/./b /mnt/link; sync; umount /mnt
'''
# type 3 (L_CI 0), type 5 'a', type 4 (L_CI 0), type 5 'b': 20 bytes
CHECKS = [
    ('fe:/link', 27, 1, 12), ('fe:/link', 56, 8, 20),
    ('data:/link', 0, 20, bytes.fromhex('03000000' '05020000' '0861' '04000000' '05020000' '0862')),
]
