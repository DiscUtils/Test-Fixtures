CASE = 'UDF-BASE-009'; ROUTE = 0
# 4 MiB, 512-byte blocks, 2000 data bytes (choices; the record leaves them open)
GUEST = """
truncate -s 4M img.img; $MKUDFFS --blocksize=512 --udfrev=0x0150 img.img
mount -t udf -o loop,rw,shortad img.img /mnt
head -c 2000 /dev/zero | tr '\\0' A >/mnt/f1; sync; umount /mnt
"""
CHECKS = [
    ('fe:/f1', 0, 2, 261),
    ('fe:/f1', 34, 2, ('mask', 7, 0)),
    ('fe:/f1', 168, 4, 0), ('fe:/f1', 172, 4, 8),
    ('nads:/f1', 0, 4, 1),
    ('fe:/f1', 56, 8, 2000),
    ('data:/f1', 0, 2000, b'A' * 2000),
]
