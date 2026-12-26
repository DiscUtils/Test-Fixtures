ID = 'UDF-INV-FTYPE-010'; ELEMENT = 0
BASE = 'UDF-FTYPE-013-r0'; CHECKSUM = 'recompute'
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --blocksize=4096 img.img
mount -t udf -o loop,rw img.img /mnt
ln -s target /mnt/subject; sync; umount /mnt
'''
EDITS = [dict(at='fe:/subject+216', offset=0, size=3108, value=(b'\x05\xff\x00\x00\x08' + b'\xff' * 254) * 12),
         dict(at='fe:/subject', offset=56, size=8, value=3108, old=11),
         dict(at='fe:/subject', offset=64, size=8, value=3108, old=11),
         dict(at='fe:/subject', offset=212, size=4, value=3108, old=11),
         dict(at='fe:/subject', offset=10, size=2, value=3308)]
SUBJECT = '/subject'
NOTE = 'own base: the recipe of UDF-FTYPE-013-r0 with --blocksize=4096, as the how of the record needs'
