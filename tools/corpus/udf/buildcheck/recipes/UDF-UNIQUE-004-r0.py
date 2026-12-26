CASE = 'UDF-UNIQUE-004'; ROUTE = 0
# pre.img keeps the state mkudffs left, to read the counter before the mount
GUEST = """
truncate -s 4M img.img; $MKUDFFS img.img
cp img.img pre.img
mount -t udf -o loop img.img /mnt
echo hello >/mnt/a; sync; umount /mnt
"""
CHECKS = [
    ('pre!fe:/', 0, 2, 266), ('pre!fe:/', 200, 8, 0),     # root EFE, uniqueID 0
    ('pre!lvid', 40, 8, 16),                              # counter left at 16
    ('fe:/', 200, 8, 0),
    ('fe:/a', 0, 2, 266), ('fe:/a', 200, 8, 16),          # first user file takes 16
]
# NOT CHECKED the FE variant at offset 160 (route 0 is the default revision); reserved range is a reader rule
