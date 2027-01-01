CASE = 'UDF-VAL-EXTENT-004'; ROUTE = 0
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --blocksize=512 --media-type=hd img.img
mount -t udf -o loop img.img /mnt
head -c 100 /dev/zero | tr '\\0' A >/mnt/f; sync; umount /mnt
'''
CHECKS = [
    ('fe:/f', 0, 2, 266),                  # EFE at the default revision 2.01
    ('fe:/f', 34, 2, ('mask', 7, 3)),
    ('fe:/f', 56, 8, 100),                 # informationLength
    ('fe:/f', 212, 4, 100),                # lengthAllocDescs
    ('data:/f', 0, 100, b'A' * 100),
]
