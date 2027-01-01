CASE = 'UDF-VAL-FILE-004'; ROUTE = 0
# one image per allocation type: img (in-ICB), short, long; default 512-byte blocks
GUEST = """
for n in img short long; do truncate -s 4M $n.img; $MKUDFFS --udfrev=0x0150 $n.img; done
mount -t udf -o loop img.img /mnt; touch /mnt/f1; sync; umount /mnt
mount -t udf -o loop,noadinicb,shortad short.img /mnt; touch /mnt/f1; sync; umount /mnt
mount -t udf -o loop,noadinicb long.img /mnt; touch /mnt/f1; sync; umount /mnt
"""
CHECKS = []
for p, t in (('', 3), ('short!', 0), ('long!', 1)):
    CHECKS += [(p + 'fe:/f1', 0, 2, 261), (p + 'fe:/f1', 34, 2, ('mask', 7, t)), (p + 'fe:/f1', 56, 8, 0),
               (p + 'fe:/f1', 172, 4, 0)]
