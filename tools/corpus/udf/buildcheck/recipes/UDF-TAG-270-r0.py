CASE = 'UDF-TAG-270'; ROUTE = 0
WRITER = ('udftools@1.3',)
# 8 MiB is a choice
HOST = 'truncate -s 8M img.img; $MKUDFFS --space=unallocbitmap img.img'
CHECKS = [
    ('sbd', 0, 2, 264),
    ('sbd', 10, 2, 0),                        # descCRCLength
    ('sbd', 8, 2, 0),                         # descCRC
]
