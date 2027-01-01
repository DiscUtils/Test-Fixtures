CASE = 'UDF-VAL-TIME-006'; ROUTE = 0
# 4 MiB (chosen), default media
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --udfrev=0x0150 img.img
mount -t udf -o loop img.img /mnt
: >/mnt/file; sync; umount /mnt
'''
CHECKS = [
    ('fe:/file', 0, 2, 261),
    ('fe:/file', 74, 2, ('ne', 0)),        # year set
    ('fe:/file', 86, 2, ('ne', 0)),        # year set
    ('fe:/file', 98, 2, ('ne', 0)),        # year set
    ('fe:/file', 84, 12, lambda i: i.get('fe:/file')[72:84]),   # same as access time: the creation time
    ('fe:/file', 96, 12, lambda i: i.get('fe:/file')[72:84]),   # same as access time: the creation time
]
