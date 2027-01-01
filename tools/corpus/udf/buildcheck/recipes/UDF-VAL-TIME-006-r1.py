CASE = 'UDF-VAL-TIME-006'; ROUTE = 1
# 4 MiB (chosen), default media
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --udfrev=0x0201 img.img
mount -t udf -o loop img.img /mnt
: >/mnt/file; sync; umount /mnt
'''
CHECKS = [
    ('fe:/file', 0, 2, 266),
    ('fe:/file', 82, 2, ('ne', 0)),        # year set
    ('fe:/file', 94, 2, ('ne', 0)),        # year set
    ('fe:/file', 106, 2, ('ne', 0)),        # year set
    ('fe:/file', 118, 2, ('ne', 0)),        # year set
    ('fe:/file', 92, 12, lambda i: i.get('fe:/file')[80:92]),   # same as access time: the creation time
    ('fe:/file', 104, 12, lambda i: i.get('fe:/file')[80:92]),   # same as access time: the creation time
    ('fe:/file', 116, 12, lambda i: i.get('fe:/file')[80:92]),   # same as access time: the creation time
]
