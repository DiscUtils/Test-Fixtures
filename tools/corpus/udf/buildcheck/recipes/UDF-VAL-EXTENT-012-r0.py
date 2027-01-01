CASE = 'UDF-VAL-EXTENT-012'; ROUTE = 0
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --media-type=hd --blocksize=2048 img.img
mount -t udf -o loop,noadinicb,shortad img.img /mnt
head -c 2048 /dev/zero | tr '\\0' A >/mnt/f
sync; umount /mnt
'''
CHECKS = [
    ('fe:/f', 0, 2, 266),
    ('fe:/f', 34, 2, ('mask', 7, 0)),
    ('fe:/f', 208, 4, 0),
    ('fe:/f', 212, 4, 8),                   # the list ends at lengthAllocDescs
    ('fe:/f', 10, 2, 208),                  # descCRCLength of this base
    ('nads:/f', 0, 4, 1),
    ('ad:/f:0', 0, 4, 2048),                # type 0
    ('fe:/f', 224, 8, bytes(8)),            # no zero-length AD counted; the slot after is blank
]
