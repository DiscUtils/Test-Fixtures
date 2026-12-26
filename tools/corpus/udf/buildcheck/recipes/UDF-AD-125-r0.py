# The route leaves the write sequence open. Chosen: two adjacent holes (the 'same-type extents'), no data, so no large image:
# a block written 1 MiB into the first hole puts its rest beside the second in the v5.17 merge window.
# Expected words worked from v5.17 udf_merge_extents (inode.c).
CASE = 'UDF-AD-125'; ROUTE = 0
WRITER = ('linux@5.17',)
GUEST = r'''
truncate -s 4M img.img; $MKUDFFS --blocksize=2048 --media-type=hd --udfrev=0x0150 img.img
mount -t udf -o loop,shortad,noadinicb img.img /mnt
truncate -s 1610610688 /mnt/f; sync          # hole of 0x3FFFF800 + hole of 0x20000000
dd if=/dev/zero of=/mnt/f bs=2048 seek=512 count=1 conv=notrunc 2>/dev/null
sync; umount /mnt
'''
CHECKS = [
    ('fe:/f', 56, 8, 1610610688),
    ('ad:/f:0', 0, 4, 0x80000000 | 0x100000),
    ('ad:/f:1', 0, 4, 2048),
    ('ad:/f:2', 0, 4, 0x80000000 | 0x3FFFF800),   # first of the merged pair: max - blocksize
    ('ad:/f:3', 0, 4, 0xA0100800),                # wrong second length (right one: 0x1FEFF800)
]
