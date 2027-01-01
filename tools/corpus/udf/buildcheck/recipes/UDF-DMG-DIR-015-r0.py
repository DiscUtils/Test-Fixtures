CASE = 'UDF-DMG-DIR-015'; ROUTE = 0
WRITER = ('linux@2.6.37',)
HOST = r'''
truncate -s 10M img.img; $MKUDFFS --blocksize=2048 --media-type=hd --udfrev=0x0150 img.img 5120
'''
# the record's sequence: f01..f45, rm f01 and f43, then one empty file with a 40-character name (an 80-byte FID)
NAME = 'n' * 40
JOB = ('mount @D1 /mnt udf bs=2048\nmkdir /mnt/d\n' + ''.join('create /mnt/d/f%02d\n' % i for i in range(1, 46))
       + 'sync\nrm /mnt/d/f01\nrm /mnt/d/f43\nsync\ncreate /mnt/d/' + NAME + '\nsync\numount /mnt\n')
CHECKS = [
    ('fe:/d', 34, 2, ('mask', 7, 1)),              # long_ad
    ('fe:/d', 56, 8, 2100),                        # informationLength
    ('nads:/d', 0, 4, 1),
    ('ad:/d:0', 0, 4, 52),                         # only the first block is covered
]
