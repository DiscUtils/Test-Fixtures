CASE = 'UDF-VAL-LVID-002'; ROUTE = 1
# capture while mounted: the image file is copied after sync, before umount
GUEST = '''
truncate -s 4M img.img; $MKUDFFS img.img
mount -t udf -o loop,rw img.img /mnt
sync; cp img.img snap.img; umount /mnt; mv snap.img img.img
'''
CHECKS = [
    ('lvid', 28, 4, 0),
    ('lvidiu', 24, 2, b'\x04\x05'),          # impIdent suffix: OS class UNIX, OS id Linux
]
# NOT CHECKED new recordingDateAndTime (needs the image before the mount)
