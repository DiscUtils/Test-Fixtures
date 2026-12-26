CASE = 'UDF-FTYPE-005'; ROUTE = 0
GUEST = """
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop img.img /mnt
mkdir /mnt/d; sync; umount /mnt
"""
CHECKS = [('fe:/', 27, 1, 4), ('fe:/d', 27, 1, 4)]
