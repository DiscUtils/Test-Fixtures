CASE = 'UDF-SPACE-220'; ROUTE = 0
WRITER = ('udftools@1.0.0b3',)
HOST = 'truncate -s 8M img.img; $MKUDFFS --blocksize=2048 img.img'
CHECKS = [
    ('fid:/lost+found', 18, 1, ('mask', 2, 2)),         # a directory in the root
    ('fe:/lost+found', 27, 1, 4),
    ('lvidiu', 36, 4, 2),                               # numDirs
    ('lvidiu', 32, 4, 0),                               # numFiles
    ('avdp', 0, 2, lambda i: 2 if len(list(i.fids(*i.lookup('/lost+found')))) == 1 else 0),   # empty (parent only)
]
