CASE = 'UDF-FE-008'; ROUTE = 1
# default image (EFE: impIdent at 168; the FE offset is 128) and a driver-made /f1
# DOUBT the '*Linux UDFFS' string of driver-made files is recalled, not read (record says unobserved)
GUEST = """
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop img.img /mnt
echo hello >/mnt/f1; sync; umount /mnt
"""
CHECKS = [
    ('fe:/f1', 0, 2, 266),
    ('fe:/f1', 169, 12, b'*Linux UDFFS'),
    ('fe:/', 169, 1, b'*'),                      # mkudffs's own entry carries an identifier
]
