CASE = 'UDF-VAL-LVID-007'; ROUTE = 0
GUEST = r'''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop img.img /mnt
echo 1 >/mnt/f1; echo 2 >/mnt/f2; echo 3 >/mnt/f3; mkdir /mnt/d1
sync; umount /mnt
'''
CHECKS = [
    ('lvid', 40, 8, 20),           # LVHD uniqueID
    ('fe:/f1', 200, 8, 16), ('fe:/f2', 200, 8, 17), ('fe:/f3', 200, 8, 18), ('fe:/d1', 200, 8, 19),
]
