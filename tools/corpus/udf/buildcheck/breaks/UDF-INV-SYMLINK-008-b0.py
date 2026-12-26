ID = 'UDF-INV-SYMLINK-008'; ELEMENT = 0
BASE = 'fresh image'; CHECKSUM = 'recompute'
# the record's base with the link target its `how` chooses
GUEST = '''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop,rw img.img /mnt
ln -s ../x /mnt/subject; sync; umount /mnt
'''
EDITS = [dict(at='data:/subject', offset=1, size=1, value=4, old=0)]
SUBJECT = '/subject'
