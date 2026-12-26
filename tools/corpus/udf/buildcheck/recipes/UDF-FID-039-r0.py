CASE = 'UDF-FID-039'; ROUTE = 0
# fresh.img: the image as mkudffs leaves it; img.img: with a Linux-made subdirectory
GUEST = """
truncate -s 4M fresh.img; $MKUDFFS fresh.img
cp fresh.img img.img
mount -t udf -o rw,loop img.img /mnt
mkdir /mnt/sub; sync; umount /mnt
"""
CHECKS = [
    ('fresh!fe:/', 56, 8, 40),                # only the parent FID, 38 padded to 40
    ('fresh!fid:/', 18, 1, ('mask', 8, 8)), ('fresh!fid:/', 19, 1, 0), ('fresh!fidpos:/', 0, 8, 0),
    ('fid:/sub/', 18, 1, ('mask', 8, 8)), ('fid:/sub/', 19, 1, 0), ('fidpos:/sub/', 0, 8, 0),
    ('fe:/sub', 56, 8, 40),                   # empty: no '.' FID
]
# NOT CHECKED readdir emits '.' and '..' (observed on a mount, not in bytes)
