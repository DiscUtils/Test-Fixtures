CASE = 'UDF-AD-120'; ROUTE = 0
WRITER = ('linux@5.17',)
GUEST = r'''
truncate -s 4M img.img; $MKUDFFS --blocksize=2048 --media-type=hd --udfrev=0x0150 img.img
mount -t udf -o loop,shortad,noadinicb img.img /mnt
head -c 3000 /dev/zero | tr '\0' A >/mnt/f; sync; umount /mnt
mount -t udf -o loop,shortad,noadinicb img.img /mnt
exec 3<>/mnt/f                               # one open file for the overwrite and the truncate
dd bs=1 count=2500 <&3 >/dev/null 2>&1; printf B >&3
truncate -s 3500 /mnt/f
exec 3>&-
sync; umount /mnt
'''
CHECKS = [
    ('fe:/f', 56, 8, 3500),
    ('nads:/f', 0, 4, 1),
    ('ad:/f:0', 0, 4, 5548),                  # 4096 + 1452: a whole block more than needed
    ('data:/f', 0, 3500, b'A' * 2500 + b'B' + b'A' * 499 + bytes(500)),
    # NOT CHECKED the further block need not be allocated in the space bitmap
]
