CASE = 'UDF-TIME-070'; ROUTE = 0
WRITER = ('linux@2.6.12',)
# 4 MiB is a choice
HOST = r'''
truncate -s 4M img.img; $MKUDFFS --blocksize=2048 img.img
'''
JOB = '''
mount @D1 /mnt udf -
write /mnt/f 0 2 x
utime /mnt/f -1 -1
sync
umount /mnt
'''
CHECKS = [
    ('fe:/f', 0, 2, 266),                     # EFE at revision 2.01: modification time at 92
    ('fe:/f', 94, 2, 1970), ('fe:/f', 96, 1, 1), ('fe:/f', 97, 1, 1),
    ('fe:/f', 98, 1, 0), ('fe:/f', 99, 1, 0),
    ('fe:/f', 100, 1, 0xFF),                  # second -1
]
