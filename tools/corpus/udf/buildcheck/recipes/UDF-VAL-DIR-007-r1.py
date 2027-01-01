CASE = 'UDF-VAL-DIR-007'; ROUTE = 1
# name straddle; the 39-character name is 39 x 'n'
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --udfrev=0x0150 --blocksize=2048 --ad=short img.img
mount -t udf -o loop img.img /mnt
for i in $(seq -w 1 44); do : >/mnt/f$i; done
: >/mnt/nnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnn; sync; umount /mnt
'''
F = 'fid:/' + 'n' * 39
CHECKS = [
    ('fe:/', 34, 2, ('mask', 7, 0)), ('fe:/', 56, 8, 2056),
    (F, 19, 1, 40), ('fidpos:/' + 'n' * 39, 0, 8, 1976),
    (F, 38, 40, b'\x08' + b'n' * 39),
]
