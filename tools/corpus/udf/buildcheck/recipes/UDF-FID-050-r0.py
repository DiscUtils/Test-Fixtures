CASE = 'UDF-FID-050'; ROUTE = 0
GUEST = '''
truncate -s 8M img.img; $MKUDFFS --blocksize=2048 --ad=short img.img
mount -t udf -o loop img.img /mnt
for i in $(seq -w 1 44); do : >/mnt/f$i; done
: >/mnt/g01; : >/mnt/g02; sync; umount /mnt
'''
CHECKS = [
    ('fe:/', 56, 8, 2064),                 # i_size
    ('fidpos:/g01', 0, 8, 1976),
    ('fidpos:/g02', 0, 8, 2020),           # starts 28 bytes before the block end and runs into the appended block
    ('fid:/g02', 19, 1, 4),
]
