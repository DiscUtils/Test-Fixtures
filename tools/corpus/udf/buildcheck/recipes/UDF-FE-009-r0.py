CASE = 'UDF-FE-009'; ROUTE = 0
# the UDF-FE-001 build
GUEST = """
truncate -s 4M img.img; $MKUDFFS --blocksize=512 --udfrev=0x0150 img.img
mount -t udf -o loop,rw,shortad img.img /mnt
head -c 2000 /dev/zero | tr '\\0' A >/mnt/f1; sync; umount /mnt
"""
CHECKS = [
    ('fe:/f1', 0, 2, 261),
    ('fe:/f1', 108, 4, 1),
    ('fe:/', 108, 4, 1),
]
