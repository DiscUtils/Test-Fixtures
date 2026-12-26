ID = 'UDF-INV-SYMLINK-013'; ELEMENT = 1
BASE = 'fresh image'; CHECKSUM = 'recompute'
# the record's base with the link target its `how` chooses
GUEST = '''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop,rw img.img /mnt
ln -s abcde /mnt/subject; sync; umount /mnt
'''
EDITS = [dict(at='ads:/subject', offset=4, size=1, value=0x10, old=8)]
SUBJECT = '/subject'
