CASE = 'UDF-VAL-LVID-004'; ROUTE = 0
WRITER = ('linux@5.0',)
# the image is copied while mounted, after sync: the cut point of the route
GUEST = '''
truncate -s 8M img.img; $MKUDFFS --media-type=hd --udfrev=0x0201 img.img
mount -t udf -o loop img.img /mnt
echo hello >/mnt/f; sync
cp img.img crash.tmp
umount /mnt; mv crash.tmp img.img
'''
def stale(i):
    # the stored CRC must differ from the CRC of the body
    b, c = i.lvid(), 0
    for x in b[16:16 + int.from_bytes(b[10:12], 'little')]:
        c ^= x << 8
        for _ in range(8):
            c = ((c << 1) ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    stored = int.from_bytes(b[8:10], 'little')
    return stored if stored != c else stored ^ 1
CHECKS = [
    ('lvid', 28, 4, 0),                            # open
    ('lvid', 8, 2, stale),
]
