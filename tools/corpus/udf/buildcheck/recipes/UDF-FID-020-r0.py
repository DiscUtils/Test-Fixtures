CASE = 'UDF-FID-020'; ROUTE = 0
# two images: parent FID only, and the deleted-FID form of the how (d/a removed on a default, strict mount)
GUEST = """
truncate -s 4M a.img; $MKUDFFS --udfrev=0x0150 --blocksize=2048 a.img
truncate -s 4M b.img; $MKUDFFS --udfrev=0x0150 --blocksize=2048 --ad=short b.img
mount -t udf -o loop b.img /mnt
mkdir /mnt/d; : >/mnt/d/a; rm /mnt/d/a; sync; umount /mnt
"""
CHECKS = [
    ('a!fe:/', 56, 8, 40),
    ('a!fid:/', 18, 1, 0x0A),
    ('b!fe:/', 0, 2, 261),                    # FE form
    ('b!fe:/', 34, 2, ('mask', 7, 0)),        # root body named by a short_ad
    ('b!fe:/d', 34, 2, ('mask', 7, 3)),       # d is in-ICB
    ('b!fe:/d', 56, 8, 80),                   # parent FID 40 + deleted FID 40
    ('b!fid:/d/a', 18, 1, 0x04),
    ('b!fid:/d/a', 20, 16, b'\0' * 16),       # icb zeroed on the strict mount
]
