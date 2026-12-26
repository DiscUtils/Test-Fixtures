CASE = 'UDF-SPACE-051'; ROUTE = 1
# the cut: the backing file is copied while mounted rw (no unmount). closed.img and after.img are the closed forms.
GUEST = '''
truncate -s 4M disk.bin; $MKUDFFS --media-type=hd disk.bin
cp disk.bin closed.img
mount -t udf -o loop disk.bin /mnt
cp disk.bin img.img
umount /mnt
cp disk.bin after.img
'''
CHECKS = [
    ('lvid', 28, 4, 0),            # integrityType open
    ('closed!lvid', 28, 4, 1),
    ('after!lvid', 28, 4, 1),      # closed again at unmount
]
