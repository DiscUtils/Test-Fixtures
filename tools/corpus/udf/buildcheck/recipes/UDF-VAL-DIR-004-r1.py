CASE = 'UDF-VAL-DIR-004'; ROUTE = 1
# UDF-VAL-DIR-002's tree (a file and a directory in the root), then the rename under nostrict
GUEST = '''
truncate -s 4M img.img; $MKUDFFS --blocksize=512 --media-type=hd img.img
mount -t udf -o loop,nostrict img.img /mnt
echo hello >/mnt/file1; mkdir /mnt/dir1; sync
mv /mnt/file1 /mnt/file1-renamed; sync; umount /mnt
'''
CHECKS = [
    ('fid:/file1', 18, 1, ('mask', 4, 4)),       # deleted bit
    ('fid:/file1', 20, 4, ('ne', 0)),            # ICB kept
    ('fid:/file1', 24, 6, lambda i: i.get('fid:/file1-renamed')[24:30]),   # same file entry
    ('fid:/file1-renamed', 18, 1, ('mask', 4, 0)),
    ('fe:/file1-renamed', 48, 2, 1),             # link count 1
]
