CASE = 'UDF-VAL-EA-016'; ROUTE = 0
# two variants of the one route: a.img is --udfrev=0x0150, img.img is --udfrev=0x0201
GUEST = '''
for v in a:0x0150 img:0x0201; do
n=${v%:*}
truncate -s 4M $n.img; $MKUDFFS --udfrev=${v#*:} $n.img
mount -t udf -o loop,rw $n.img /mnt
mknod /mnt/cdev c 1 3; sync; umount /mnt
done
'''
CHECKS = []
# (image, FE tag, header size, L_EA offset, descVersion, NSR)
for p, tag, hdr, lea, ver, nsr in (('a!', 261, 176, 168, 2, b'+NSR02'), ('', 266, 216, 208, 3, b'+NSR03')):
    fe = p + 'fe:/cdev'
    CHECKS += [
        (p + 'pd', 25, 6, nsr),
        (fe, 0, 2, tag), (fe, lea, 4, 80),
        (fe, hdr, 2, 262), (fe, hdr + 2, 2, ver),
        (fe, hdr + 12, 4, (lambda p: lambda i: int.from_bytes(i.get('fe:/cdev')[12:16], 'little'))(p)),
        (fe, hdr + 24, 4, 12), (fe, hdr + 28, 1, 1),        # device specification attribute
    ]
