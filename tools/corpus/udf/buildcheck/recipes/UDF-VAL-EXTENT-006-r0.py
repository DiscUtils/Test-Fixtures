CASE = 'UDF-VAL-EXTENT-006'; ROUTE = 0
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --blocksize=512 --media-type=hd img.img
mount -t udf -o loop,noadinicb,shortad img.img /mnt
head -c 512 /dev/zero | tr '\\0' A >chunk
cat chunk >/mnt/f
dd if=chunk of=/mnt/f bs=512 seek=4 count=1 conv=notrunc
sync; umount /mnt
'''
CHECKS = [
    ('fe:/f', 34, 2, ('mask', 7, 0)),
    ('fe:/f', 56, 8, 2560),
    ('nads:/f', 0, 4, 3),
    ('ad:/f:0', 0, 4, 512),
    ('ad:/f:1', 0, 4, 0x80000000 | 1536), ('ad:/f:1', 4, 4, 0),    # hole: type 2, position 0
    ('ad:/f:2', 0, 4, 512),
    ('data:/f', 512, 1536, bytes(1536)),
]
