CASE = 'UDF-VAL-FILE-003'; ROUTE = 0
# one.img holds link count 1, img.img link count 2 (ln); 2000 data bytes (choice), default mount rw
GUEST = """
truncate -s 4M one.img; $MKUDFFS --blocksize=512 --udfrev=0x0150 one.img
mount -t udf -o loop,rw one.img /mnt
head -c 2000 /dev/zero | tr '\\0' A >/mnt/f1; sync; umount /mnt
cp one.img img.img
mount -t udf -o loop,rw img.img /mnt
ln /mnt/f1 /mnt/f2; sync; umount /mnt
"""
CHECKS = [
    ('one!fe:/f1', 0, 2, 261), ('one!fe:/f1', 48, 2, 1),
    ('one!fe:/f1', 34, 2, ('ne', 3)),
    ('fe:/f1', 0, 2, 261), ('fe:/f1', 48, 2, 2), ('fe:/f2', 48, 2, 2),
    ('fid:/f2', 24, 6, lambda i: i.get('fid:/f1')[24:30]),
    ('fe:/f1', 34, 2, ('mask', 4, 0)),                 # data not in-ICB (short_ad or long_ad)
    ('data:/f1', 0, 2000, b'A' * 2000),
]
