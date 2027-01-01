CASE = 'UDF-BASE-002'; ROUTE = 0
# /f is the 2,0,2 list, /g the 0,2,0,2 list of the route
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --media-type=hd --blocksize=2048 img.img
mount -t udf -o loop,noadinicb,shortad img.img /mnt
head -c 2048 /dev/zero | tr '\\0' A >chunk
dd if=chunk of=/mnt/f bs=2048 seek=1 count=1
truncate -s 6144 /mnt/f
cat chunk >/mnt/g
dd if=chunk of=/mnt/g bs=2048 seek=2 count=1 conv=notrunc
truncate -s 10240 /mnt/g
sync; umount /mnt
'''
H = 0x80000000
CHECKS = [
    ('fe:/f', 34, 2, ('mask', 7, 0)), ('fe:/f', 56, 8, 6144),
    ('nads:/f', 0, 4, 3),
    ('ad:/f:0', 0, 4, H | 2048), ('ad:/f:0', 4, 4, 0),
    ('ad:/f:1', 0, 4, 2048),
    ('ad:/f:2', 0, 4, H | 2048), ('ad:/f:2', 4, 4, 0),
    ('data:/f', 0, 2048, bytes(2048)), ('data:/f', 2048, 2048, b'A' * 2048), ('data:/f', 4096, 2048, bytes(2048)),
    ('fe:/g', 34, 2, ('mask', 7, 0)), ('fe:/g', 56, 8, 10240),
    ('nads:/g', 0, 4, 4),
    ('ad:/g:0', 0, 4, 2048),
    ('ad:/g:1', 0, 4, H | 2048), ('ad:/g:1', 4, 4, 0),
    ('ad:/g:2', 0, 4, 2048),
    ('ad:/g:3', 0, 4, H | 4096), ('ad:/g:3', 4, 4, 0),
]
