CASE = 'UDF-VAL-EXTENT-023'; ROUTE = 0
WRITER = ('linux@5.0',)
GUEST = r'''
truncate -s 4M img.img; $MKUDFFS --blocksize=2048 --media-type=hd --udfrev=0x0150 img.img
mount -t udf -o loop,shortad,noadinicb img.img /mnt
head -c 100 /dev/zero | tr '\0' A >/mnt/f; truncate -s 150 /mnt/f
sync; umount /mnt
'''
def claim(cond):
    # the FE/EFE tag identifier when cond holds, else a value that never matches (expected 'adde' in a failure)
    return ('fe:/f', 0, 2, lambda i: int.from_bytes(i.get('fe:/f')[0:2], 'little') if cond(i) else 0xDEAD)
def ads(i):
    # (raw, type, length, partition, block) of /f
    return i.ads(*i.lookup('f'))
CHECKS = [
    ('fe:/f', 0, 2, 261),
    ('fe:/f', 34, 2, ('mask', 7, 0)),
    ('fe:/f', 56, 8, 150),                    # informationLength
    ('nads:/f', 0, 4, 1),
    ('ad:/f:0', 0, 4, 100),                   # extents sum to 100, recorded
    ('data:/f', 0, 100, b'A' * 100),
    claim(lambda i: i.pblock(0, ads(i)[0][4])[100:150] == bytes(50)),
]
