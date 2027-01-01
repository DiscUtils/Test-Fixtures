CASE = 'UDF-VAL-ICB-013'; ROUTE = 0
# one file with all three bits (mode 07755)
GUEST = '''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop,rw img.img /mnt
: >/mnt/f; chmod 07755 /mnt/f; sync; umount /mnt
'''
CHECKS = [('fe:/f', 34, 2, ('mask', 0x1C0, 0x1C0))]
