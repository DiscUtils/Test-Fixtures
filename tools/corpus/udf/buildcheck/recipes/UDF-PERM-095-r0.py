CASE = 'UDF-PERM-095'; ROUTE = 0
WRITER = ('linux@5.0',)
GUEST = '''
truncate -s 8M img.img; $MKUDFFS --media-type=hd --udfrev=0x0201 img.img
mount -t udf -o loop img.img /mnt
: >/mnt/f; chmod 0644 /mnt/f; sync; umount /mnt
'''
CHECKS = [('fe:/f', 44, 4, 0x1884)]
