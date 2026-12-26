ID = 'UDF-INV-AD-020'; ELEMENT = 0
BASE = 'fresh image'; CHECKSUM = 'recompute'
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --media-type=hd --blocksize=2048 --udfrev=0x0150 img.img
mount -t udf -o loop,noadinicb,shortad img.img /mnt
head -c 2048 /dev/zero | tr '\\0' A >/mnt/f; sync; umount /mnt
'''
# the record's offsets 8, 16 and 20 count from the allocation descriptors (FE byte 176, L_EA 0)
EDITS = [dict(at='fe:/f', offset=10, size=2, value=lambda v: v.num('fe:/f', 10, 2) + 16),
         dict(at='fe:/f', offset=172, size=4, value=24, old=8),
         dict(at='fe:/f+176', offset=8, size=8, value=bytes(8), same_ok='the terminator slot holds zeros already'),
         dict(at='fe:/f+176', offset=16, size=4, value=lambda v: v.bs),
         dict(at='fe:/f+176', offset=20, size=4, value=lambda v: v.free(1)[0])]
SUBJECT = '/f'
